/**
 * @name 获取变量引用所解析到的变量
 * @description 获取变量使用引用所解析到的目标变量。
 */

import python

from Variable target, NameNode ref
where ref = target.getAUse()
select ref, target, "Variable reference resolves to this target variable."
