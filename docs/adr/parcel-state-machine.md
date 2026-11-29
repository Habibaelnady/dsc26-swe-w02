
# Parcel Lifecycle in a Pure Python Module

## Status

Accepted

## Context

The parcel lifecycle contains business rules for dispatch,
delivery, failed attempts, retries, and returns.
These rules may change independently from the HTTP API.

## Decision

Keep the parcel lifecycle in app/domain.py as pure Python.
The API layer will call apply_event() instead of implementing
the lifecycle rules itself.

## Consequences

The lifecycle can be tested independently without starting
a web server. The API remains separate from business logic.
