import functools
from functools import lru_cache


                             
@functools.lru_cache(maxsize=10)
def not_a_generator():
    return 1

                             
@lru_cache(maxsize=10)
def not_a_generator():
    return 1


                             
@lru_cache
def not_a_generator():
    return 1


                                 
@functools.lru_cache(maxsize=10)
def generator():
    yield 1

                                 
@lru_cache(maxsize=10)
def generator():
    yield 1


                                 
@lru_cache
def generator():
    yield 1
