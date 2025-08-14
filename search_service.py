import os
import requests
import json
import logging
import urllib.parse
import asyncio
from typing import Optional, Dict, Any
from smart_search_engine import SmartSearchEngine

class SearchService:
    def __init__(self):
        self.enabled = True  # Всегда включен - используем только DuckDuckGo
        
        # Инициализируем умную поисковую систему
        try:
            self.smart_engine = SmartSearchEngine()
            self.smart_search_enabled = True
            logging.info("Поиск в интернете включен: DuckDuckGo + SmartSearch")
        except Exception as e:
            self.smart_engine = None
            self.smart_search_enabled = False
            logging.warning(f"Не удалось инициализировать умный поиск: {e}")
            logging.info("Поиск в интернете включен: DuckDuckGo (fallback режим)")
    
    def search(self, query: str, semantic_analysis=None, user_context: Optional[Dict[str, Any]] = None) -> Optional[str]:
        """Поиск информации в интернете через умную систему или DuckDuckGo"""
        if not self.enabled:
            return None
        
        # Попытка умного поиска
        if self.smart_search_enabled and self.smart_engine:
            try:
                smart_result = self.smart_engine.smart_search(query, semantic_analysis, user_context)
                
                if smart_result.confidence_score > 0.4:  # Достаточно высокая уверенность
                    result = self._format_smart_search_result(smart_result, query)
                    if result:
                        return result
                else:
                    logging.info(f"Умный поиск: низкая уверенность ({smart_result.confidence_score:.2f}), используем fallback")
                    
            except Exception as e:
                logging.error(f"Ошибка умного поиска: {e}")
        
        # Fallback на обычный поиск DuckDuckGo
        result = self._search_duckduckgo(query)
        if result:
            return result
        
        # Если ничего не найдено
        return f"🔍 **Поиск информации в интернете**\n\nК сожалению, в данный момент не удалось получить актуальную информацию по запросу '{query}' из DuckDuckGo. Это может быть связано с временными ограничениями доступа к сервису."
    
    def _format_smart_search_result(self, smart_result, query: str) -> str:
        """Форматирование результата умного поиска"""
        
        if not smart_result.aggregated_content:
            return None
        
        # Основной контент
        formatted_result = f"🔍 **Умный поиск: {query}**\n\n"
        formatted_result += smart_result.aggregated_content
        
        # Добавляем информацию о поиске
        strategy_names = {
            'quick': 'Быстрый поиск',
            'general': 'Общий поиск',
            'technical': 'Технический поиск',
            'news': 'Поиск новостей',
            'research': 'Исследовательский поиск'
        }
        
        strategy_name = strategy_names.get(smart_result.search_strategy, 'Умный поиск')
        
        # Добавляем метаинформацию
        meta_info = f"\n\n*{strategy_name}"
        if smart_result.processing_time > 0:
            meta_info += f" • {smart_result.processing_time:.1f}с"
        if smart_result.confidence_score > 0:
            confidence_percent = int(smart_result.confidence_score * 100)
            meta_info += f" • Уверенность: {confidence_percent}%"
        meta_info += "*"
        
        formatted_result += meta_info
        
        return formatted_result
    
    def _search_duckduckgo(self, query: str) -> Optional[str]:
        """Поиск через DuckDuckGo используя готовую библиотеку"""
        try:
            # Переводим русские поисковые фразы в английские для лучших результатов
            translated_query = self._translate_query_to_english(query)
            logging.info(f"Переведенный запрос: {translated_query}")
            
            from duckduckgo_search import DDGS
            
            # Создаем экземпляр DDGS
            ddgs = DDGS()
            
            # Сначала пробуем получить instant answer
            try:
                answers = ddgs.answers(translated_query)
                if answers:
                    # Форматируем instant answer
                    answer = answers[0]
                    result = f"📋 **{answer.get('title', 'Информация')}:**\n{answer.get('answer', answer.get('text', ''))}"
                    
                    if answer.get('url'):
                        result += f"\n\n📚 **Источник:** {answer['url']}"
                        
                    return f"🔍 **Информация из DuckDuckGo:**\n\n{result}"
            except Exception as e:
                logging.debug(f"Instant answers недоступны: {str(e)}")
            
            # Если instant answer нет, делаем обычный поиск
            try:
                results = list(ddgs.text(translated_query, max_results=3))
                
                if results:
                    result_parts = []
                    
                    for i, result in enumerate(results, 1):
                        title = result.get('title', '').strip()
                        body = result.get('body', '').strip()
                        href = result.get('href', '').strip()
                        
                        if title and body:
                            formatted_result = f"**{i}. {title}**\n{body}"
                            if href:
                                formatted_result += f"\n🔗 {href}"
                            result_parts.append(formatted_result)
                    
                    if result_parts:
                        formatted_results = "\n\n".join(result_parts)
                        return f"🔍 **Результаты поиска DuckDuckGo:**\n\n{formatted_results}"
                        
            except Exception as e:
                logging.error(f"Поиск DuckDuckGo не удался: {str(e)}")
            
            return None
                
        except Exception as e:
            logging.error(f"Ошибка при поиске DuckDuckGo: {str(e)}")
            return None
    

    

    
    def _format_duckduckgo_response(self, data: dict) -> Optional[str]:
        """Форматирование ответа от DuckDuckGo API"""
        result_parts = []
        
        # Основной ответ
        if data.get('Abstract'):
            result_parts.append(f"📋 **Краткая информация:**\n{data['Abstract']}")
        elif data.get('AbstractText'):
            result_parts.append(f"📋 **Краткая информация:**\n{data['AbstractText']}")
        
        # Определение
        if data.get('Definition'):
            result_parts.append(f"📖 **Определение:**\n{data['Definition']}")
        
        # Быстрый ответ
        if data.get('Answer'):
            result_parts.append(f"💡 **Быстрый ответ:**\n{data['Answer']}")
        
        # Связанные темы
        if data.get('RelatedTopics'):
            topics = []
            for topic in data['RelatedTopics'][:3]:
                if isinstance(topic, dict) and topic.get('Text'):
                    topics.append(f"• {topic['Text'][:100]}...")
            if topics:
                result_parts.append(f"🔗 **Связанные темы:**\n" + "\n".join(topics))
        
        # Результаты поиска
        if data.get('Results'):
            results = []
            for result in data['Results'][:2]:
                if isinstance(result, dict) and result.get('Text'):
                    results.append(f"• {result['Text']}")
            if results:
                result_parts.append(f"🔎 **Дополнительные результаты:**\n" + "\n".join(results))
        
        if result_parts:
            result = "\n\n".join(result_parts)
            
            # Добавляем источник
            if data.get('AbstractURL'):
                result += f"\n\n📚 **Источник:** {data['AbstractURL']}"
            elif data.get('OfficialWebsite'):
                result += f"\n\n🌐 **Официальный сайт:** {data['OfficialWebsite']}"
            
            return f"🔍 **Информация из DuckDuckGo:**\n\n{result}"
        
        return None


    
    def _translate_query_to_english(self, query: str) -> str:
        """Переводим русские запросы в английские для лучших результатов DuckDuckGo"""
        query_lower = query.lower().strip()
        
        # Словарь базовых переводов
        translations = {
            # Информационные запросы
            "что такое": "what is",
            "кто такой": "who is", 
            "расскажи о": "tell about",
            "расскажи про": "tell about",
            "информация о": "information about",
            "данные о": "data about",
            "определение": "definition",
            "история": "history",
            "биография": "biography",
            
            # Новости и актуальные события
            "последние новости": "latest news",
            "свежие новости": "recent news", 
            "что происходит": "what happens",
            "актуальная информация": "current information",
            "что нового": "what's new",
            "новости": "news",
            
            # Технологии
            "последняя версия": "latest version",
            "новая версия": "new version",
            "обновление": "update",
            "выпуск": "release",
            
            # Финансы
            "курс": "exchange rate",
            "цена": "price",
            "стоимость": "cost",
            "котировки": "quotes",
            
            # Погода
            "погода": "weather",
            "прогноз": "forecast", 
            "температура": "temperature",
            "климат": "climate"
        }
        
        # Применяем переводы
        translated = query_lower
        for ru_phrase, en_phrase in translations.items():
            translated = translated.replace(ru_phrase, en_phrase)
        
        # Если оригинальный запрос был полностью на русском и мы его перевели, возвращаем переведенную версию
        if translated != query_lower:
            return translated
        
        # Иначе возвращаем оригинальный запрос
        return query