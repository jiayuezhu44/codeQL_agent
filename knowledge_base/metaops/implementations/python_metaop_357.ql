import python
from With w, Call openCall
where w.contains(openCall) and
  openCall.getFunc() instanceof Name and
  openCall.getFunc().(Name).getId() = "open"
select openCall, w
