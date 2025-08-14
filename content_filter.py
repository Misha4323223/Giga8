"""
Фильтр контента для умной поисковой системы

Функции:
- Фильтрация низкокачественного контента
- Проверка актуальности информации
- Детекция спама и нерелевантного контента
- Оценка достоверности источников
"""

import re
import logging
from datetime import datetime, timedelta
from typing import List, Dict, Any, Optional, Tuple
from urllib.parse import urlparse


class ContentFilter:
    """Фильтр и оценщик качества контента"""
    
    def __init__(self):
        """Инициализация фильтра контента"""
        
        # Паттерны спама и низкокачественного контента
        self.spam_patterns = [
            r'(купить|скидка|акция|распродажа)\s+\d+%',
            r'жми\s+(здесь|сюда|тут)',
            r'бесплатно\s+(скачать|получить)',
            r'лучшие\s+(цены|предложения)',
            r'(заработок|доход)\s+без\s+вложений',
            r'(секрет|тайна)\s+успеха',
            r'(чудо|волшебный)\s+(способ|метод)'
        ]
        
        # Признаки качественного контента
        self.quality_indicators = [
            r'\d{4}-\d{2}-\d{2}',  # Даты
            r'исследование\s+показало',
            r'согласно\s+(данным|статистике)',
            r'эксперты\s+(считают|полагают)',
            r'источник[и]?:\s*',
            r'ссылк[ау]\s+на\s+источник',
            r'по\s+данным\s+\w+',
            r'официальны[йе]\s+(данные|источник)'
        ]
        
        # Нежелательные домены
        self.blacklist_domains = [
            'spam-site.com',
            'clickbait-news.ru',
            'fake-info.net'
        ]
        
        # Минимальные требования к контенту
        self.min_content_length = 50
        self.min_title_length = 10
        
        logging.info("Фильтр контента инициализирован")
    
    def filter_results(self, results: List[Any], query: str, expansion_data: Dict[str, Any]) -> List[Any]:
        """Основная функция фильтрации результатов"""
        
        if not results:
            return []
        
        filtered_results = []
        
        for result in results:
            # Основные проверки качества
            quality_score = self._evaluate_content_quality(result)
            spam_score = self._detect_spam(result)
            relevance_score = self._check_relevance(result, query, expansion_data)
            freshness_score = self._evaluate_freshness(result, expansion_data)
            
            # Комбинированная оценка
            combined_score = (
                quality_score * 0.3 +
                (1 - spam_score) * 0.2 +  # Инвертируем спам-скор
                relevance_score * 0.3 +
                freshness_score * 0.2
            )
            
            # Фильтруем по минимальному порогу
            if combined_score >= 0.4:
                # Обновляем оценки в результате
                result.quality_score = combined_score
                result.spam_score = spam_score
                result.freshness_score = freshness_score
                
                filtered_results.append(result)
            else:
                logging.debug(f"Отфильтрован результат с низкой оценкой: {combined_score:.2f}")
        
        logging.info(f"Отфильтровано {len(results) - len(filtered_results)} из {len(results)} результатов")
        
        return self._rank_results(filtered_results)
    
    def _evaluate_content_quality(self, result: Any) -> float:
        """Оценка качества контента"""
        
        quality_score = 0.0
        
        # Проверяем длину контента
        content_length = len(result.content) if result.content else 0
        if content_length >= self.min_content_length:
            quality_score += 0.2
        
        # Проверяем длину заголовка
        title_length = len(result.title) if result.title else 0
        if title_length >= self.min_title_length:
            quality_score += 0.1
        
        # Проверяем наличие признаков качественного контента
        text_to_check = f"{result.title} {result.content}".lower()
        
        quality_indicators_found = 0
        for pattern in self.quality_indicators:
            if re.search(pattern, text_to_check, re.IGNORECASE):
                quality_indicators_found += 1
        
        # Бонус за индикаторы качества
        quality_score += min(quality_indicators_found * 0.1, 0.4)
        
        # Проверяем структурированность текста
        if self._has_good_structure(result.content):
            quality_score += 0.2
        
        # Проверяем URL
        url_quality = self._evaluate_url_quality(result.url)
        quality_score += url_quality * 0.1
        
        return min(quality_score, 1.0)
    
    def _detect_spam(self, result: Any) -> float:
        """Детекция спама (возвращает вероятность спама от 0 до 1)"""
        
        spam_score = 0.0
        text_to_check = f"{result.title} {result.content}".lower()
        
        # Проверяем спам-паттерны
        spam_patterns_found = 0
        for pattern in self.spam_patterns:
            if re.search(pattern, text_to_check, re.IGNORECASE):
                spam_patterns_found += 1
        
        spam_score += min(spam_patterns_found * 0.3, 0.9)
        
        # Проверяем избыточное использование заглавных букв
        if result.title:
            upper_ratio = len([c for c in result.title if c.isupper()]) / len(result.title)
            if upper_ratio > 0.5:
                spam_score += 0.3
        
        # Проверяем избыточное использование восклицательных знаков
        exclamation_count = text_to_check.count('!')
        if exclamation_count > 3:
            spam_score += min(exclamation_count * 0.1, 0.4)
        
        # Проверяем домен в черном списке
        if self._is_blacklisted_domain(result.url):
            spam_score += 0.8
        
        return min(spam_score, 1.0)
    
    def _check_relevance(self, result: Any, query: str, expansion_data: Dict[str, Any]) -> float:
        """Проверка релевантности результата запросу"""
        
        relevance_score = 0.0
        query_lower = query.lower()
        text_to_check = f"{result.title} {result.content}".lower()
        
        # Точное совпадение ключевых слов
        query_words = query_lower.split()
        matched_words = sum(1 for word in query_words if word in text_to_check)
        word_match_ratio = matched_words / len(query_words) if query_words else 0
        relevance_score += word_match_ratio * 0.5
        
        # Проверяем расширенные запросы
        if expansion_data.get('expanded_queries'):
            for expanded_query in expansion_data['expanded_queries'][1:]:
                expanded_words = expanded_query.lower().split()
                expanded_matched = sum(1 for word in expanded_words if word in text_to_check)
                expanded_ratio = expanded_matched / len(expanded_words) if expanded_words else 0
                relevance_score += expanded_ratio * 0.1
        
        # Проверяем сущности из семантического анализа
        if expansion_data.get('entities'):
            for entity in expansion_data['entities'][:3]:
                if ':' in entity:
                    entity_value = entity.split(':', 1)[1].lower()
                    if entity_value in text_to_check:
                        relevance_score += 0.1
        
        # Бонус за совпадение в заголовке
        title_lower = result.title.lower() if result.title else ""
        title_matched = sum(1 for word in query_words if word in title_lower)
        title_ratio = title_matched / len(query_words) if query_words else 0
        relevance_score += title_ratio * 0.2
        
        return min(relevance_score, 1.0)
    
    def _evaluate_freshness(self, result: Any, expansion_data: Dict[str, Any]) -> float:
        """Оценка свежести информации"""
        
        # Если временной контекст не важен, возвращаем нейтральную оценку
        if not expansion_data.get('time_context'):
            return 0.5
        
        time_context = expansion_data['time_context']
        
        # Если нужна актуальная информация
        if time_context.get('search_period') == 'recent':
            # Ищем временные маркеры в тексте
            text_to_check = f"{result.title} {result.content}".lower()
            
            # Современные временные маркеры
            recent_markers = ['2024', '2025', 'сегодня', 'вчера', 'на этой неделе', 'недавно']
            recent_found = sum(1 for marker in recent_markers if marker in text_to_check)
            
            if recent_found > 0:
                return 0.9
            
            # Старые временные маркеры (штраф)
            old_markers = ['2020', '2021', '2022', '2023']
            old_found = sum(1 for marker in old_markers if marker in text_to_check)
            
            if old_found > 0:
                return 0.2
            
            return 0.5  # Нет явных временных маркеров
        
        return 0.5  # Для других случаев
    
    def _has_good_structure(self, content: str) -> bool:
        """Проверка хорошей структуры текста"""
        
        if not content:
            return False
        
        # Проверяем наличие предложений разной длины
        sentences = re.split(r'[.!?]+', content)
        if len(sentences) < 3:
            return False
        
        # Проверяем разнообразие длины предложений
        sentence_lengths = [len(s.split()) for s in sentences if s.strip()]
        if not sentence_lengths:
            return False
        
        avg_length = sum(sentence_lengths) / len(sentence_lengths)
        if avg_length < 5 or avg_length > 50:  # Слишком короткие или длинные предложения
            return False
        
        # Проверяем наличие абзацев
        paragraphs = content.split('\n\n')
        if len(paragraphs) > 1:
            return True
        
        return len(content) > 200  # Достаточно длинный текст
    
    def _evaluate_url_quality(self, url: str) -> float:
        """Оценка качества URL"""
        
        if not url:
            return 0.0
        
        try:
            parsed = urlparse(url)
            domain = parsed.netloc.lower()
            
            # Качественные домены
            quality_domains = ['.edu', '.gov', '.org', 'wikipedia.', 'github.com', 'stackoverflow.com']
            for quality_domain in quality_domains:
                if quality_domain in domain:
                    return 1.0
            
            # Подозрительные признаки в URL
            suspicious_patterns = [
                r'\d+\.\d+\.\d+\.\d+',  # IP адрес вместо домена
                r'[a-z]{20,}',  # Очень длинные случайные строки
                r'\.tk$|\.ml$|\.ga$',  # Подозрительные домены верхнего уровня
            ]
            
            for pattern in suspicious_patterns:
                if re.search(pattern, url):
                    return 0.2
            
            return 0.5  # Нейтральная оценка
            
        except:
            return 0.0
    
    def _is_blacklisted_domain(self, url: str) -> bool:
        """Проверка домена в черном списке"""
        
        if not url:
            return False
        
        try:
            parsed = urlparse(url)
            domain = parsed.netloc.lower()
            
            for blacklisted in self.blacklist_domains:
                if blacklisted in domain:
                    return True
            
            return False
            
        except:
            return False
    
    def _rank_results(self, results: List[Any]) -> List[Any]:
        """Ранжирование отфильтрованных результатов"""
        
        # Сортируем по комбинированной оценке качества
        def ranking_score(result):
            base_score = result.quality_score
            
            # Бонус за источник
            if hasattr(result, 'source'):
                if result.source == 'wikipedia':
                    base_score += 0.1
                elif result.source == 'duckduckgo' and result.quality_score > 0.7:
                    base_score += 0.05
            
            # Штраф за спам
            if hasattr(result, 'spam_score'):
                base_score -= result.spam_score * 0.3
            
            return base_score
        
        ranked_results = sorted(results, key=ranking_score, reverse=True)
        
        # Логируем топ-3 результата для отладки
        for i, result in enumerate(ranked_results[:3], 1):
            logging.debug(f"Топ-{i}: {result.title[:50]}... (оценка: {ranking_score(result):.2f})")
        
        return ranked_results
    
    def get_filter_stats(self, original_count: int, filtered_count: int) -> Dict[str, Any]:
        """Получение статистики фильтрации"""
        
        return {
            'original_results': original_count,
            'filtered_results': filtered_count,
            'filtered_out': original_count - filtered_count,
            'filter_rate': (original_count - filtered_count) / original_count if original_count > 0 else 0,
            'quality_threshold': 0.4,
            'spam_patterns_count': len(self.spam_patterns),
            'quality_indicators_count': len(self.quality_indicators)
        }