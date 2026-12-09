import java
from LocalVariableDecl v
where v.getEnclosingCallable().getName() = "m" and not exists(v.getInitializer().getBasicBlock().getAPredecessor())
select v.getName()
