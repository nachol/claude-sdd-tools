Implement the class `HoldBook` in `holds.py`, at the top level of the project.
Use Python and the standard library only. `holds.py` already defines the `Hold`
class and the error classes `KeyConflict`, `CapacityExceeded`, `HoldExpired` and
`HoldNotFound`; keep their names. The four errors derive from `Exception`; none
of them is a `ValueError` or a subclass of another one.

A `HoldBook` keeps temporary holds on a number of units. It is created as
`HoldBook(capacity, clock)`, where `clock()` returns the current time in seconds.
The clock never goes backwards. Thread safety is not needed.

**Arguments**

- `capacity`, `quantity` and `ttl_s` are integers above 0. A `bool` does not count
  as an integer here, and neither does a float such as `2.0`.
- `key` is a non-empty string.
- Any other value of these four raises `ValueError`. `hold` checks all its
  arguments before anything else, so an invalid argument raises `ValueError` even
  when the key already has a hold.

**`hold(key, quantity, ttl_s)`**

- It creates a pending hold and returns it as a `Hold` with `id`, `key`,
  `quantity` and `expires_at`. `expires_at` is the value of `clock()` at this
  call plus `ttl_s`.
- `id` is a non-empty string. A book never gives the same id to two holds.
- While the hold of a key is pending or confirmed, a call with the same key and
  quantity returns that same hold, whatever valid `ttl_s` is given, and even with
  no units left. The repeat does not change `expires_at`.
- While the hold of a key is pending or confirmed, a call with the same key and
  another quantity raises `KeyConflict`, also when that quantity is more than the
  free units.
- Otherwise, a quantity of more than the free units raises `CapacityExceeded`. A
  quantity equal to the free units is allowed.

**`available()`**

It returns the number of free units: `capacity` minus the quantities of all
pending and confirmed holds. A pending hold that has expired does not count.

**`confirm(hold_id)` and `release(hold_id)`**

Both return `None`.

- `confirm` makes a pending hold permanent: it never expires. A second call for a
  confirmed hold changes nothing.
- `release` frees a pending or confirmed hold: its units and its key are free
  again, and its id is unknown from then on.
- An unknown id raises `HoldNotFound`. This includes a released id, also after the
  time at which the hold would have expired, and any value that was never an id of
  this book, of any type.

**Expiry**

A pending hold expires when `clock()` reaches `expires_at`, that is, when
`clock() >= expires_at`. Its units and its key are then free again, even if no
method was called in between. From then on, `confirm` and `release` with its id
raise `HoldExpired`, every time and for as long as the book exists, also after the
key has a new hold.

A call that raises an error changes nothing.
