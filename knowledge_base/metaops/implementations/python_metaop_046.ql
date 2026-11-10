/**
 * @name python_metaop_046_dataclass
 * @description Generated final CodeQL for MetaOp: 检查类是否为 dataclass
 * @kind problem
 * @problem.severity recommendation
 * @id py/metaop/manual/python_metaop_046_dataclass
 */

import python

from Class c, Expr decorator
where decorator = c.getADecorator() and (
    (
    decorator instanceof Name and decorator.(Name).getId() = "dataclass"
    or
    decorator instanceof Attribute and decorator.(Attribute).getName() = "dataclass"
  )
    or
    decorator instanceof Call and exists(Expr callee |
      callee = decorator.(Call).getASubExpression() and (
    callee instanceof Name and callee.(Name).getId() = "dataclass"
    or
    callee instanceof Attribute and callee.(Attribute).getName() = "dataclass"
  )
    )
  )
select c, decorator, "Class is decorated as a dataclass."
