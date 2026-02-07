import os

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(BASE_DIR, 'data')


class Config:
    SECRET_KEY = os.environ.get('SECRET_KEY', 'dev-budget-tracker-key')
    DATABASE = os.path.join(DATA_DIR, 'budget.db')
    DATA_DIR = DATA_DIR
