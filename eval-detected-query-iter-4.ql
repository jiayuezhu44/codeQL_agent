/**
 * @name Externally controlled input used in eval
 * @description Detects dynamically constructed content passed to the first argument of Python's eval().
 * @kind problem
 * @problem.severity warning
 * @id eval-detected
 * @tags security
 *       external/cwe/cwe-094
 */

import python

/** A call to the Python built-in eval with an expression argument. */
class EvalCall extends Call {
  EvalCall() {
    getFunc() instanceof Name and
    getFunc().(Name).getId() = "eval"
  }

  /** The expression evaluated by this call. */
  Expr getEvaluatedExpression() {
    result = this.getArg(0)
  }
}

/**
 * An eval argument whose value is not just a literal constant.
 *
 * This deliberately models the dynamic forms present in the Python AST:
 * calls such as str.format, function parameters, and f-strings containing
 * at least one formatted value. A name bound to a module-level constant is
 * therefore not treated as externally controlled content.
 */
predicate isDynamicEvalArgument(Expr argument) {
  argument instanceof Call
  or
  exists(Name name |
    argument = name and
    name.getVariable().isParameter()
  )
  or
  exists(Fstring f, FormattedValue value |
    argument = f and
    value = f.getAValue()
  )
}

from EvalCall call
where
  isDynamicEvalArgument(call.getEvaluatedExpression())
select call,
  "Dynamically constructed content is passed to eval()."