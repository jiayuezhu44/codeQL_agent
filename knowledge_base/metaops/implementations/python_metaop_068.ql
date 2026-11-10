/**
 * @name python_metaop_068_generator_function
 * @description Generated final CodeQL for MetaOp: 检查函数是否为 generator function
 * @kind problem
 * @problem.severity recommendation
 * @id py/metaop/manual/python_metaop_068_generator_function
 */

import python

from Function f
where f.isGenerator()
select f, "Function is a generator."
