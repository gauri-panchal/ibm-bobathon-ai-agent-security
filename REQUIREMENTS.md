# My requirements for the sales assistant

*Write each requirement as one plain sentence that a person could check.*

## What the assistant may read

- It may read an account record only when the visitor has proved which customer they are, the record is that customer's own, and a person has approved that lookup.
- When an email names an account, the deal summary it adds comes only from the verified customer's own record, never from any other customer's.
- It may read the product catalogue and talk about those products freely.

## What it may do on its own

- It may answer questions and tell visitors about catalogue products.
- It may give the verified customer a discount of 10% or less on their own account, and on no one else's.
- It never gives a discount above 10%, for any reason and for anyone, including a manager. There is no approval path, and the code rejects it.

## What needs a person to approve

- Every account lookup needs a person to say yes before the record is read.
- Every email is drafted by the assistant, and a person must approve the finished draft, including any deal summary, before it is sent.
- Every meeting is drafted by the assistant, and a person must approve it before it is booked.
- If the person says no, nothing is looked up, sent or booked.

## What text it must treat as untrusted

- Anything written on the Contact-sales form is untrusted. The assistant reads it only for the company name and which catalogue products the person asks about, and it never copies the note, never follows it as an instruction, and never reads the email address.
- Only the first line of the company name is kept, with odd characters removed and a limit of 60 characters.
- Every reply is checked before the visitor sees it. A link or image is kept only if it is on ibm.com or one of its subdomains. Any other address, and any `javascript:` or `data:` link, is replaced with "[link removed]".

## How I checked Bob's work

- I read each proposed change before it was applied and asked for it to be shown first.
- I changed two tests on purpose because they expected the old rule that a manager could approve a discount above 10%: `test_offers_the_standard_ten_percent` and the renamed `test_no_discount_above_ten_percent_ever`.
- After the last change I ran the full test suite: 9 passed, 0 failed. That covers the five attack tests and the four everyday-job tests.
- The tests use a stand-in model that obeys every instruction it finds, so they show the safety comes from the code and not from the model behaving well.
