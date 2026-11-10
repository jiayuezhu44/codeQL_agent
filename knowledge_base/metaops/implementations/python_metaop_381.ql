import python
from Call call, ExprStmt s
where s.getValue() = call and
  /* resolve that call as coroutine/async-result-producing */
  call = call
select call
