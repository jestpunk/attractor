from datetime import datetime, timedelta
from telethon.sync import TelegramClient
from dotenv import load_dotenv
import os

class TelegramCollector:
    def __init__(self, session_name='collector_session'):
        load_dotenv()
        
        self.api_id = os.getenv('API_ID')
        self.api_hash = os.getenv('API_HASH')
        
        self.session_name = session_name
        self.client = None
    
    def __enter__(self):
        self.client = TelegramClient(self.session_name, self.api_id, self.api_hash)
        self.client.start()
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        if self.client:
            self.client.disconnect()
    
    def collect_from_source(self, source, days):
        """Собирает посты из канала за указанное количество дней"""
        posts = []
        since_date = datetime.now() - timedelta(days=days)
        
        try:
            entity = self.client.get_entity(source)
            messages = self.client.get_messages(entity, limit=10, offset_date=since_date)
            
            for message in messages:
                if message.text:
                    posts.append({
                        'id': message.id,
                        'date': message.date,
                        'text': message.text
                    })
                    
        except Exception as e:
            print(f"Ошибка: {e}")
        
        return posts

# Использование класса
with TelegramCollector() as collector:
    posts = collector.collect_from_source('@digital_ninjaa', 300)
        
    with open("texts.txt", "w") as fp:
        for post in posts:
            fp.write(post['text'].replace("\n", " ") + "\n")
    
    print(f"Собрано {len(posts)} постов")