/**
 * @name Callable entry basic block
 * @kind problem
 * @id java_metaop_434
 */
import java
import codeql.controlflow.BasicBlock

from EntryBasicBlock bb, Callable c
where bb.getEnclosingCallable() = c and not c instanceof Constructor
select bb, "Entry basic block of " + c.toString()

