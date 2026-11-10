import python
import semmle.python.Exprs

from Annotation ann, Subscript sub, Expr base
where
  sub = ann and
  base = sub.getObject()
select ann, "Parse the annotation structurally (for example a subscripted generic) and return its base/type-argument component, rather than matching toString()."