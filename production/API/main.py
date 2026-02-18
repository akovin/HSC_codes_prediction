from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
import pickle
import numpy as np
import pandas as pd
from typing import List, Dict
from contextlib import asynccontextmanager
import re
import nltk
from nltk.corpus import stopwords
from pymorphy3 import MorphAnalyzer
from sklearn.feature_extraction.text import CountVectorizer, TfidfVectorizer

@asynccontextmanager
async def lifespan(app: FastAPI):
    global vectorizer, model, label_encoder, morph, stop_words_ru, stop_words_en

    morph = MorphAnalyzer()
    stop_words_ru = set(stopwords.words('russian'))
    stop_words_en = set(stopwords.words('english'))
    try:
        # Загрузка векторайзера
        with open('../preprocessed_data/vectorizer_tfidf_1k_tokens.pkl', 'rb') as f:
            vectorizer = pickle.load(f)
        
        # Загрузка модели
        with open('../models/xgb_model_1k_tokens_cpu.pkl', 'rb') as f:
            model = pickle.load(f)
        
        # Загрузка HS кодов для создания label_encoder
        with open('../preprocessed_data/hs_codes.pkl', 'rb') as f:
            hs_codes = pickle.load(f)
        
        # Создаем label_encoder как в ноутбуке
        from sklearn.preprocessing import LabelEncoder
        label_encoder = LabelEncoder()
        
        # Убираем классы с одним образцом как в ноутбуке
        from collections import Counter
        class_counts = Counter(hs_codes)
        single_sample_classes = [cls for cls, count in class_counts.items() if count < 2]
        filtered_hs_codes = [cls for cls in hs_codes if cls not in single_sample_classes]
        
        label_encoder.fit(filtered_hs_codes)
        
        print("Модели успешно загружены")
        print(f"Количество классов: {len(label_encoder.classes_)}")
        
    except Exception as e:
        print(f"Ошибка при загрузке моделей: {e}")
        raise e
    
    yield
    
    # Shutdown (cleanup if needed)
    print("Shutting down...")

app = FastAPI(
    title="HS Code Classification API",
    description="API для классификации товаров по HS кодам",
    version="1.0.0",
    lifespan=lifespan
)

# Глобальные переменные для моделей
# vectorizer = None
# model = None
# label_encoder = None

class ClassificationRequest(BaseModel):
    text: str

class PredictionResult(BaseModel):
    hs_code: str
    probability: float
    rank: int

class ClassificationResponse(BaseModel):
    predictions: List[PredictionResult]
    input_text: str

class HSCodesList(BaseModel):
    hs_codes: List[str]

def preprocess_text(text: str) -> str:
    text = re.sub(r'[^\w\s]', '', text.lower())
    text = re.sub(r'\d+', '', text)
    
    tokens = nltk.word_tokenize(text, language='russian')
    
    lemmas = [morph.parse(token)[0].normal_form for token in tokens]
    
    filtered_words = [
        word for word in lemmas 
        if word not in stop_words_ru 
        and word not in stop_words_en 
        and len(word) > 2
    ]
    
    print(' '.join(filtered_words))

    return ' '.join(filtered_words)



@app.get("/")
async def root():
    """Корневой эндпоинт"""
    return {
        "message": "HS Code Classification API",
        "version": "1.0.0",
        "endpoints": {
            "classify": "/classify (POST) - классификация текста",
            "hs_codes": "/hs-codes (GET) - список всех HS кодов"
        }
    }

@app.post("/classify", response_model=ClassificationResponse)
async def classify_text(request: ClassificationRequest):
    """Классификация текста и возврат 5 наиболее вероятных HS кодов"""
    if not vectorizer or not model or not label_encoder:
        raise HTTPException(status_code=500, detail="Модели не загружены")
    
    if not request.text.strip():
        raise HTTPException(status_code=400, detail="Текст не может быть пустым")
    
    try:
        # Препроцессинг текста
        processed_text = preprocess_text(request.text)

        print(processed_text)
        if not processed_text.strip():
            raise HTTPException(status_code=400, detail="После обработки текст стал пустым")
        
        # Векторизация
        text_vectorized = vectorizer.transform([processed_text])

        # print(text_vectorized)
        text_vectorized_dense = text_vectorized.toarray()
        # Предсказание вероятностей
        probabilities = model.predict_proba(text_vectorized_dense)[0]
        
        # print(probabilities)

        # Получаем топ-5 предсказаний
        top_5_indices = np.argsort(probabilities)[-5:][::-1]
        # print(top_5_indices)
        top_5_probs = probabilities[top_5_indices]
        # print(top_5_probs)
        top_5_codes = label_encoder.inverse_transform(top_5_indices)
        
        # print(top_5_codes)
        # Формируем ответ
        predictions = []
        for i, (hs_code, prob) in enumerate(zip(top_5_codes, top_5_probs), 1):
            predictions.append(
                PredictionResult(
                    hs_code=str(hs_code),
                    probability=float(prob),
                    rank=i
                )
            )
        
        # print(predictions)
        return ClassificationResponse(
            predictions=predictions,
            input_text=request.text
        )
    
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Ошибка при классификации: {str(e)}")

@app.get("/hs-codes", response_model=HSCodesList)  # Исправлено: HSCodesList вместо HS CodesList
async def get_hs_codes():
    """Получение списка всех доступных HS кодов"""
    if not label_encoder:
        raise HTTPException(status_code=500, detail="Модели не загружены")
    
    try:
        hs_codes_list = [str(code) for code in label_encoder.classes_]
        return HSCodesList(hs_codes=hs_codes_list)  # Исправлено
    
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Ошибка при получении списка кодов: {str(e)}")

@app.get("/health")
async def health_check():
    """Проверка статуса API"""
    return {
        "status": "healthy",
        "models_loaded": all([vectorizer, model, label_encoder]),
        "total_hs_codes": len(label_encoder.classes_) if label_encoder else 0
    }

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)