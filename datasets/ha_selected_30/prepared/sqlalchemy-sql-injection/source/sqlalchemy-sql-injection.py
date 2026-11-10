                                  
def bad1(var):
    session.query(MyClass).distinct("foo={}".format(var))

                                  
def bad2(var):
    query = cls.query.join(DeploymentPermission).having(
        "oops{}".format(var)
    )

                                  
def bad3(var):
    query = cls.query.group_by(
        "oops{}".format(var)
    )

                                  
def bad4(var):
    query = query.order_by("oops{}".format(var)).limit(limit)

                                  
def bad5(var):
    query = query.filter("oops{}".format(var)).limit(limit)

                              
def ok1(cls, deployment: "Deployment", token_name: str) -> str:
    query = cls.query(DeploymentPermission).distinct(
        cls.id == DeploymentPermission.token_id,
    )

                              
def ok2(cls, deployment: "Deployment", token_name: str) -> str:
    query = cls.query.join(DeploymentPermission).having(
        cls == hello
    )

                              
def ok3(var):
    query = cls.query.group_by(
        var=3)

                              
def ok4(var):
    query = query.order_by(desc(Scan.started_at)).limit(limit)

                              
def ok5(var):
    query = query.filter(var==5).limit(limit)

                              
def ok6(var):
    query = query.filter("oops{}".bindparams(var)).limit(limit)
