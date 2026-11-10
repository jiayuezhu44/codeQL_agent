/**
 * @name python_metaop_066_classmethod
 * @description Generated final CodeQL for MetaOp: 检查方法是否为 classmethod
 * @kind problem
 * @problem.severity recommendation
 * @id py/metaop/manual/python_metaop_066_classmethod
 */

import python

from Function f, Expr decorator
where decorator = f.getADecorator() and (
    (
    decorator instanceof Name and decorator.(Name).getId() = "classmethod"
    or
    decorator instanceof Attribute and decorator.(Attribute).getName() = "classmethod"
  )
    or
    decorator instanceof Call and exists(Expr callee |
      callee = decorator.(Call).getASubExpression() and (
    callee instanceof Name and callee.(Name).getId() = "classmethod"
    or
    callee instanceof Attribute and callee.(Attribute).getName() = "classmethod"
  )
    )
  )
select f, decorator, "Function has this method decorator."
