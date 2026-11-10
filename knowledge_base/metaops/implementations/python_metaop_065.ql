/**
 * @name python_metaop_065_staticmethod
 * @description Generated final CodeQL for MetaOp: 检查方法是否为 staticmethod
 * @kind problem
 * @problem.severity recommendation
 * @id py/metaop/manual/python_metaop_065_staticmethod
 */

import python

from Function f, Expr decorator
where decorator = f.getADecorator() and (
    (
    decorator instanceof Name and decorator.(Name).getId() = "staticmethod"
    or
    decorator instanceof Attribute and decorator.(Attribute).getName() = "staticmethod"
  )
    or
    decorator instanceof Call and exists(Expr callee |
      callee = decorator.(Call).getASubExpression() and (
    callee instanceof Name and callee.(Name).getId() = "staticmethod"
    or
    callee instanceof Attribute and callee.(Attribute).getName() = "staticmethod"
  )
    )
  )
select f, decorator, "Function has this method decorator."
