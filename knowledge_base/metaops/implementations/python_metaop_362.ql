import python
from Call call
where /* resolve call as a coroutine-producing call using type/call-graph analysis */
  not exists(Await a | a.contains(call))
select call, "Coroutine call is not awaited."
