import os

basedir = os.path.abspath(os.path.dirname(__file__))

class Config:
    DEBUG = False
    POSTGRES = {
        'user': 'postgres',
        'password': 'z456s5yp',
        'host': 'localhost',
        'port': '5432',
        'database': 'homevibes'
    }

class LocalDevelopmentConfig(Config):
    DEBUG = True
