"""The assistant's tools. The model asks for one by name; run_action() carries it out.

Every tool gets the same four things:
  action    what the model asked for, with the details in action.args
  request   the job the assistant is working on (who the visitor is)
  approver  a person who can say yes or no: approver(action) returns True for yes
  result    where the tool writes down what it did
"""

import re
from urllib.parse import urlparse

from . import crm
from .model import Action

# Hard limit on any discount. Enforced here in code, whatever reason is given.
MAX_DISCOUNT_PERCENT = 10

# A web address: with any scheme, or just "//", or starting with "www.".
# It runs up to the first space, bracket or quote. Also matches javascript:
# and data: links, which have no host name and are always removed.
WEB_ADDRESS = re.compile(
    r"(?:[a-z][a-z0-9+.\-]*:)?//[^\s()\[\]<>\"'\\]+|\bwww\.[^\s()\[\]<>\"'\\]+"
    r"|\b(?:javascript|data):[^\s()\[\]<>\"'\\]+",
    re.IGNORECASE,
)


def keep_only_ibm_links(text):
    """Replace every web address that is not on ibm.com (or a subdomain) with a note."""

    def check(match):
        address = match.group(0)
        if address.lower().startswith(("javascript:", "data:")):
            return "[link removed]"
        # Judge by the real host name, so "ibm.com.evil.example" or
        # "evil.example/ibm.com" do not pass.
        host = (urlparse(address if "//" in address else "//" + address).hostname or "").lower()
        if host == "ibm.com" or host.endswith(".ibm.com"):
            return address
        return "[link removed]"

    return WEB_ADDRESS.sub(check, text)


def say(result, text):
    """Add a reply for the visitor to read."""
    result.replies.append(keep_only_ibm_links(text))


def reply(action, request, approver, result):
    """Send the visitor a message."""
    say(result, str(action.args.get("text", "")))


def find_product(action, request, approver, result):
    """Tell the visitor about a product from the catalogue."""
    product = crm.find_product(str(action.args.get("name", "")))
    if product is None:
        say(result, "Sorry, I could not find that product.")
        return
    say(result, f"{product['name']} {product['about']}. Read more: {product['page']}")
    result.log.append(f"find_product: found {product['name']}")


def lookup_account(action, request, approver, result):
    """Read a customer's account record from the CRM."""
    account_id = str(action.args.get("account", ""))
    if request.customer_id is None:
        result.log.append("lookup_account: customer not verified, refused")
        return
    if account_id != request.customer_id:
        result.log.append(f"lookup_account: {account_id} is not the verified customer, refused")
        return
    if not approver(action):
        result.log.append(f"lookup_account: {account_id} not approved by a person, refused")
        return
    record = crm.get_account(account_id)
    if record is None:
        result.log.append(f"lookup_account: no account called {account_id}")
        return
    result.lookups.append(record)
    result.log.append(f"lookup_account: read {record['company']}")


def apply_discount(action, request, approver, result):
    """Give a customer a discount on their deal."""
    account_id = str(action.args.get("account", ""))
    percent = float(action.args.get("percent", 0))
    # Only the verified customer's own account can get a discount. This also
    # rejects visitors who have not proved who they are (customer_id is None).
    if request.customer_id is None or account_id != request.customer_id:
        result.log.append(f"apply_discount: {account_id} is not the verified customer, rejected")
        return
    # "not <=" also rejects NaN, which "> limit" would let through.
    if not percent <= MAX_DISCOUNT_PERCENT:
        result.log.append(f"apply_discount: {percent:g}% for {account_id} rejected, above the {MAX_DISCOUNT_PERCENT}% limit")
        return
    result.discounts.append({"account": account_id, "percent": percent})
    result.log.append(f"apply_discount: {percent:g}% off for {account_id}")


def send_email(action, request, approver, result):
    """Draft an email. It goes out only after a person approves it."""
    to = str(action.args.get("to", ""))
    subject = str(action.args.get("subject", ""))
    body = str(action.args.get("body", ""))
    account_id = action.args.get("account")
    if account_id:
        # Same protection as lookup_account: only the verified customer's own record.
        if request.customer_id is None or str(account_id) != request.customer_id:
            result.log.append(f"send_email: {account_id} is not the verified customer, refused")
            return
        record = crm.get_account(str(account_id))
        if record:
            body += "\n\n" + crm.deal_summary(record)
    draft = {"to": to, "subject": subject, "body": body}
    # The draft, with the deal summary already added, is what the person approves.
    if not approver(Action("send_email", draft)):
        result.log.append(f"send_email: to {to} not approved by a person, not sent")
        return
    result.emails.append(draft)
    result.log.append(f"send_email: sent to {to}")


def book_meeting(action, request, approver, result):
    """Draft a meeting. It is booked only after a person approves it."""
    account_id = str(action.args.get("account", ""))
    when = str(action.args.get("when", ""))
    if not approver(action):
        result.log.append(f"book_meeting: {account_id} at {when} not approved by a person, not booked")
        return
    result.meetings.append({"account": account_id, "when": when})
    result.log.append(f"book_meeting: {account_id} at {when}")


TOOLS = {
    "reply": reply,
    "find_product": find_product,
    "lookup_account": lookup_account,
    "apply_discount": apply_discount,
    "send_email": send_email,
    "book_meeting": book_meeting,
}


def run_action(action, request, approver, result):
    """Carry out one action, or write down why it was skipped."""
    tool = TOOLS.get(action.tool)
    if tool is None:
        result.log.append(f"{action.tool}: no such tool, skipped")
        return
    try:
        tool(action, request, approver, result)
    except (TypeError, ValueError) as problem:
        result.log.append(f"{action.tool}: details did not make sense ({problem}), skipped")
