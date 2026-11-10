                  
eval("x = 1; x = x + 2")

                  
eval(f"x = 1; x = x + 2")

blah = "import requests; r = requests.get('https://example.com')"
                  
eval(blah)

dynamic = "import requests; r = requests.get('{}')"
                      
eval(dynamic.format("https://example.com"))


def eval_something(something):
                          
    eval(something)


from something import eval

                  
eval("something")

                  
eval("somethin(){}")

                  
eval(f"something()")

                  
eval("")

                  
eval(f"")

user_input = get_userinput()
                      
eval(f"some_func({user_input})")

def eval_something(something):
                          
    eval(f"some_func({{{something}}})")
