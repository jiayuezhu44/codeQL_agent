from urllib.request import Request

def test1():
                                         
    Request("ftp://example.com")

def test1_ok():
                                     
    Request("sftp://example.com")

def test2():
                                         
    url = "ftp://example.com"
                                         
    Request(url)

def test2_ok():
                                     
    url = "sftp://example.com"
    Request(url)

                                     
def test3(url = "ftp://example.com"):
    Request(url)

                                 
def test3_ok(url = "sftp://example.com"):
    Request(url)
