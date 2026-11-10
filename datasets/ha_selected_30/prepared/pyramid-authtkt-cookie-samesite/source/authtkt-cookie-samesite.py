from pyramid.authentication import AuthTktCookieHelper, AuthTktAuthenticationPolicy


### True positives ###


def bad1():
                                             
    authtkt = AuthTktCookieHelper(secret="test", samesite=None)


def bad2():
                                             
    authtkt = AuthTktAuthenticationPolicy(secret="test", samesite=None)


### True negatives ###


def good1():
                                         
    authtkt = AuthTktCookieHelper(secret="test")


def good2():
                                         
    authtkt = AuthTktCookieHelper(secret="test", samesite='Lax')


def good3():
                                         
    authtkt = AuthTktAuthenticationPolicy(secret="test")


def good4():
                                         
    authtkt = AuthTktAuthenticationPolicy(secret="test", samesite='Lax')
