
# Cursor-Based Pagination

## Status

Accepted

## Context

The parcel list may change while clients are moving
between pages. Parcels can change their states.

## Decision

Use cursor-based pagination instead of offset pagination.
The cursor represents the creation position of the last
returned parcel.

## Consequences

Clients can continue listing parcels without skipping
or repeating later parcels when earlier parcels change state.
