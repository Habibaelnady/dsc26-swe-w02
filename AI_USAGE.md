
## Tools

- ChatGPT: Used to understand the task
  implement Review the API implementation.

## What AI got wrong

- The initial API setup was only a minimal application
  to verify that Uvicorn could start. It was not the
  complete task implementation.

## In my own words

### 1. Why does listParcels need a cursor rather than an offset?

A cursor remembers the last position in the list so we can continue from where we stopped unlike offset pagination&#x20;

it avoids skipping or repeating parcels when the list changes between requests

### 2. Which of your four operations would break the courier app
if you renamed one field, and who would have to approve that change?

Renaming the type field in recordParcelEvent could break the courier app because it depends on this field to send delivery events the backend API team and the courier app team along with the API owner must approve and coordinate this change
