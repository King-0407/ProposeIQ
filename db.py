from pymongo import MongoClient
from config import MONGO_URI, DB_NAME

client = MongoClient(MONGO_URI)
db = client[DB_NAME]

users = db["users"]
rfps_collection = db["rfps"]
products_collection = db["products"]   # NEW: company product catalogue
