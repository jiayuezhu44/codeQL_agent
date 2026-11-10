/**
 * @name python_metaop_073_x_decorator
 * @description Generated final CodeQL for MetaOp: 检查函数是否具有指定的 x decorator
 * @kind problem
 * @problem.severity recommendation
 * @id py/metaop/manual/python_metaop_073_x_decorator
 */

import python

from Function f, Expr decorator
where decorator = f.getADecorator() and (
    (
    decorator instanceof Name and decorator.(Name).getId() = "deco"
    or
    decorator instanceof Attribute and decorator.(Attribute).getName() = "deco"
  )
    or
    decorator instanceof Call and exists(Expr callee |
      callee = decorator.(Call).getASubExpression() and (
    callee instanceof Name and callee.(Name).getId() = "deco"
    or
    callee instanceof Attribute and callee.(Attribute).getName() = "deco"
  )
    )
  )
select f, decorator, "Function has the specified decorator."
