import python

/** Functions whose body contains an asynchronous with statement. */
from Function f, AsyncWith aw
where
  f.contains(aw)
select f, "Async/generator MetaOp matched."
