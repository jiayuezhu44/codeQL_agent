import flask
from flask import response as r

app = flask.Flask(__name__)
                                
app.config['WTF_CSRF_ENABLED'] = False

                                
app.config["WTF_CSRF_ENABLED"] = False

                             
app.config["WTF_CSRF_ENABLED"] = True
                             
app.config["SESSION_COOKIE_SECURE"] = False

                                 
app.config.WTF_CSRF_ENABLED = False
                             
app.config.WTF_CSRF_ENABLED = True

# DICT UPDATE
################

app.config.update(
    SECRET_KEY='192b9bdd22ab9ed4d12e236c78afcb9a393ec15f71bbf5dc987d54727823bcbf',
                                     
    WTF_CSRF_ENABLED = False,
    TESTING=False
)

# It's okay to do this during testing
app.config.update(
    SECRET_KEY='192b9bdd22ab9ed4d12e236c78afcb9a393ec15f71bbf5dc987d54727823bcbf',
                                 
    WTF_CSRF_ENABLED = False,
    TESTING=True
)

# FROM OBJECT
################

# custom class
appconfig = MyAppConfig()
                                 
appconfig.WTF_CSRF_ENABLED = False

app.config.from_object(appconfig)

# this file itself
SECRET_KEY = 'development key'
                                 
WTF_CSRF_ENABLED = False

app.config.from_object(__name__)

# FROM MAPPING
################

app.config.from_mapping(
    SECRET_KEY='192b9bdd22ab9ed4d12e236c78afcb9a393ec15f71bbf5dc987d54727823bcbf',
                                     
    WTF_CSRF_ENABLED = False,
)

# It's okay to do this during testing
app.config.from_mapping(
    SECRET_KEY='192b9bdd22ab9ed4d12e236c78afcb9a393ec15f71bbf5dc987d54727823bcbf',
                                 
    WTF_CSRF_ENABLED = False,
    TESTING=True
)

@app.route("/index")
def index():
    return 'hello world'
