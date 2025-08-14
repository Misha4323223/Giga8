"""
Расширитель поисковых запросов для умной системы поиска

Функции:
- Разложение сложных запросов на подзапросы
- Добавление синонимов и связанных терминов
- Определение временного контекста
- Географическая локализация
- Техническая специализация запросов
"""

import re
import logging
from typing import List, Dict, Any, Optional, Tuple
from datetime import datetime, timedelta


class QueryExpander:
    """Расширитель и оптимизатор поисковых запросов"""
    
    def __init__(self):
        """Инициализация расширителя запросов"""
        
        # Синонимы и связанные термины
        self.synonyms = {
            'цена': ['стоимость', 'курс', 'тариф', 'расценки', 'прайс'],
            'новости': ['события', 'сводки', 'информация', 'обновления'],
            'погода': ['климат', 'температура', 'прогноз', 'метеосводка'],
            'курс': ['котировки', 'цена', 'стоимость', 'валюта'],
            'работа': ['вакансии', 'трудоустройство', 'карьера', 'джоб'],
            'недвижимость': ['квартиры', 'дома', 'жилье', 'аренда', 'продажа'],
            'технологии': ['IT', 'программирование', 'разработка', 'софт'],
            'здоровье': ['медицина', 'лечение', 'болезни', 'врачи']
        }
        
        # Временные индикаторы
        self.time_patterns = {
            'сегодня': 0,
            'вчера': -1,
            'завтра': 1,
            'на этой неделе': 0,
            'на прошлой неделе': -7,
            'в этом месяце': 0,
            'в прошлом месяце': -30,
            'в этом году': 0,
            'в прошлом году': -365,
            'за последний год': -365,
            'за последние': -30,  # по умолчанию
            'актуальные': 0,
            'свежие': 0,
            'последние': -7
        }
        
        # Географические маркеры
        self.geo_markers = {
            'москва': 'Moscow Russia',
            'санкт-петербург': 'Saint Petersburg Russia',
            'спб': 'Saint Petersburg Russia',
            'россия': 'Russia',
            'рф': 'Russia',
            'украина': 'Ukraine',
            'беларусь': 'Belarus',
            'казахстан': 'Kazakhstan'
        }
        
        # Технические домены
        self.tech_domains = {
            'python': ['programming', 'development', 'coding'],
            'javascript': ['web development', 'frontend', 'nodejs'],
            'react': ['frontend', 'web development', 'javascript'],
            'ai': ['artificial intelligence', 'machine learning', 'ML'],
            'blockchain': ['cryptocurrency', 'bitcoin', 'ethereum'],
            'docker': ['containerization', 'devops', 'deployment']
        }
        
        logging.info("Расширитель запросов инициализирован")
    
    def expand_query(self, original_query: str, context: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """Основная функция расширения запроса"""
        
        expansion_result = {
            'original_query': original_query,
            'expanded_queries': [],
            'sub_queries': [],
            'time_context': None,
            'geo_context': None,
            'domain_context': None,
            'search_strategy': 'general',
            'priority_sources': [],
            'filters': {}
        }
        
        # Нормализуем запрос
        normalized_query = self._normalize_query(original_query)
        
        # Анализируем временной контекст
        time_info = self._extract_time_context(normalized_query)
        if time_info:
            expansion_result['time_context'] = time_info
            expansion_result['filters']['time_range'] = time_info
        
        # Анализируем географический контекст
        geo_info = self._extract_geo_context(normalized_query)
        if geo_info:
            expansion_result['geo_context'] = geo_info
            expansion_result['filters']['location'] = geo_info
        
        # Определяем техническую область
        domain_info = self._detect_domain(normalized_query)
        if domain_info:
            expansion_result['domain_context'] = domain_info
            expansion_result['search_strategy'] = 'technical'
            expansion_result['priority_sources'] = self._get_priority_sources(domain_info)
        
        # Создаем расширенные запросы
        expanded = self._create_expanded_queries(normalized_query, context)
        expansion_result['expanded_queries'] = expanded
        
        # Создаем подзапросы для сложных вопросов
        sub_queries = self._create_sub_queries(normalized_query)
        expansion_result['sub_queries'] = sub_queries
        
        # Определяем стратегию поиска
        strategy = self._determine_search_strategy(normalized_query, expansion_result)
        expansion_result['search_strategy'] = strategy
        
        logging.info(f"Запрос расширен: {len(expanded)} вариантов, {len(sub_queries)} подзапросов, стратегия: {strategy}")
        
        return expansion_result
    
    def _normalize_query(self, query: str) -> str:
        """Нормализация запроса"""
        # Приведение к нижнему регистру
        normalized = query.lower().strip()
        
        # Удаление лишних пробелов
        normalized = re.sub(r'\s+', ' ', normalized)
        
        # Замена некоторых символов
        normalized = normalized.replace('ё', 'е')
        
        return normalized
    
    def _extract_time_context(self, query: str) -> Optional[Dict[str, Any]]:
        """Извлечение временного контекста из запроса"""
        
        for pattern, days_offset in self.time_patterns.items():
            if pattern in query:
                base_date = datetime.now()
                target_date = base_date + timedelta(days=days_offset)
                
                return {
                    'pattern': pattern,
                    'base_date': base_date.isoformat(),
                    'target_date': target_date.isoformat(),
                    'days_offset': days_offset,
                    'search_period': 'recent' if days_offset >= -30 else 'historical'
                }
        
        # Поиск конкретных дат
        date_patterns = [
            r'(\d{1,2})\.(\d{1,2})\.(\d{4})',  # ДД.ММ.ГГГГ
            r'(\d{4})-(\d{1,2})-(\d{1,2})',   # ГГГГ-ММ-ДД
            r'(\d{1,2}) (января|февраля|марта|апреля|мая|июня|июля|августа|сентября|октября|ноября|декабря)'
        ]
        
        for pattern in date_patterns:
            match = re.search(pattern, query)
            if match:
                return {
                    'pattern': 'specific_date',
                    'matched_text': match.group(),
                    'search_period': 'targeted'
                }
        
        return None
    
    def _extract_geo_context(self, query: str) -> Optional[Dict[str, str]]:
        """Извлечение географического контекста"""
        
        for geo_key, geo_value in self.geo_markers.items():
            if geo_key in query:
                return {
                    'detected_location': geo_key,
                    'search_location': geo_value,
                    'localization': 'ru' if 'russia' in geo_value.lower() else 'en'
                }
        
        return None
    
    def _detect_domain(self, query: str) -> Optional[str]:
        """Определение технической области запроса"""
        
        for tech_term, related_terms in self.tech_domains.items():
            if tech_term in query:
                return tech_term
        
        # Проверяем связанные термины
        for tech_term, related_terms in self.tech_domains.items():
            for related in related_terms:
                if related in query:
                    return tech_term
        
        # Специальные паттерны
        if any(word in query for word in ['программирование', 'код', 'разработка', 'api']):
            return 'programming'
        
        if any(word in query for word in ['финансы', 'банк', 'инвестиции', 'акции']):
            return 'finance'
        
        if any(word in query for word in ['медицина', 'здоровье', 'болезнь', 'лечение']):
            return 'medical'
        
        return None
    
    def _get_priority_sources(self, domain: str) -> List[str]:
        """Определение приоритетных источников для домена"""
        
        source_mapping = {
            'programming': ['stackoverflow', 'github', 'docs', 'dev.to'],
            'python': ['python.org', 'pypi.org', 'realpython.com'],
            'javascript': ['mdn', 'nodejs.org', 'javascript.info'],
            'finance': ['cbr.ru', 'investing.com', 'finance.yahoo.com'],
            'medical': ['who.int', 'nih.gov', 'pubmed'],
            'news': ['interfax.ru', 'ria.ru', 'tass.ru', 'bbc.com']
        }
        
        return source_mapping.get(domain, [])
    
    def _create_expanded_queries(self, query: str, context: Optional[Dict[str, Any]] = None) -> List[str]:
        """Создание расширенных вариантов запроса"""
        
        expanded_queries = [query]  # Исходный запрос всегда включаем
        
        # Добавляем синонимы
        words = query.split()
        for i, word in enumerate(words):
            if word in self.synonyms:
                for synonym in self.synonyms[word][:2]:  # Берем первые 2 синонима
                    new_query = words.copy()
                    new_query[i] = synonym
                    expanded_queries.append(' '.join(new_query))
        
        # Добавляем связанные термины из контекста
        if context and 'entities' in context:
            for entity in context['entities'][:2]:  # Топ-2 сущности
                if ':' in entity:
                    entity_value = entity.split(':', 1)[1]
                    expanded_queries.append(f"{query} {entity_value}")
        
        # Добавляем вариации для сложных запросов
        if len(words) > 3:
            # Короткая версия (ключевые слова)
            key_words = [w for w in words if len(w) > 3 and w not in ['как', 'что', 'где', 'когда', 'почему']]
            if key_words:
                expanded_queries.append(' '.join(key_words[:3]))
        
        # Удаляем дубликаты и ограничиваем количество
        unique_queries = list(dict.fromkeys(expanded_queries))
        return unique_queries[:5]
    
    def _create_sub_queries(self, query: str) -> List[Dict[str, str]]:
        """Создание подзапросов для сложных вопросов"""
        
        sub_queries = []
        
        # Паттерны для разбиения сложных запросов
        complex_patterns = [
            # "Как X влияет на Y"
            r'как (.+?) влияет на (.+)',
            # "Разница между X и Y"
            r'разниц[ау] между (.+?) и (.+)',
            # "Преимущества и недостатки X"
            r'преимущества и недостатки (.+)',
            # "История развития X"
            r'истори[ия] развития (.+)',
            # "X в Y году"
            r'(.+?) в (\d{4}) году'
        ]
        
        for pattern in complex_patterns:
            match = re.search(pattern, query, re.IGNORECASE)
            if match:
                groups = match.groups()
                
                if 'влияет' in pattern:
                    sub_queries.extend([
                        {'query': f"что такое {groups[0]}", 'type': 'definition'},
                        {'query': f"что такое {groups[1]}", 'type': 'definition'},
                        {'query': f"влияние {groups[0]} на {groups[1]}", 'type': 'relation'}
                    ])
                
                elif 'разниц' in pattern:
                    sub_queries.extend([
                        {'query': f"{groups[0]} определение", 'type': 'definition'},
                        {'query': f"{groups[1]} определение", 'type': 'definition'},
                        {'query': f"сравнение {groups[0]} {groups[1]}", 'type': 'comparison'}
                    ])
                
                elif 'преимущества' in pattern:
                    sub_queries.extend([
                        {'query': f"преимущества {groups[0]}", 'type': 'advantages'},
                        {'query': f"недостатки {groups[0]}", 'type': 'disadvantages'}
                    ])
        
        # Общие подзапросы для длинных вопросов
        if len(query.split()) > 6:
            # Извлекаем ключевые существительные
            words = query.split()
            nouns = [w for w in words if len(w) > 4 and not w.startswith(('как', 'что', 'где'))]
            
            if nouns:
                main_topic = nouns[0]
                sub_queries.append({
                    'query': f"{main_topic} определение",
                    'type': 'background'
                })
        
        return sub_queries[:3]  # Ограничиваем количество подзапросов
    
    def _determine_search_strategy(self, query: str, expansion_data: Dict[str, Any]) -> str:
        """Определение стратегии поиска"""
        
        # Техническая стратегия
        if expansion_data.get('domain_context'):
            return 'technical'
        
        # Новостная стратегия
        if expansion_data.get('time_context') and expansion_data['time_context']['days_offset'] >= -7:
            return 'news'
        
        # Локальная стратегия
        if expansion_data.get('geo_context'):
            return 'local'
        
        # Исследовательская стратегия для сложных вопросов
        if len(expansion_data.get('sub_queries', [])) > 1:
            return 'research'
        
        # Быстрая стратегия для простых вопросов
        if len(query.split()) <= 3:
            return 'quick'
        
        return 'general'
    
    def optimize_for_source(self, query: str, source_type: str) -> str:
        """Оптимизация запроса под конкретный источник"""
        
        if source_type == 'wikipedia':
            # Для Wikipedia убираем вопросительные слова
            optimized = re.sub(r'^(что такое|как|где|когда|почему)\s+', '', query, flags=re.IGNORECASE)
            return optimized.strip()
        
        elif source_type == 'news':
            # Для новостей добавляем временной контекст если его нет
            if not any(word in query for word in ['сегодня', 'вчера', 'новости', 'последние']):
                return f"{query} последние новости"
            return query
        
        elif source_type == 'technical':
            # Для технических источников добавляем контекст
            if not any(word in query for word in ['documentation', 'tutorial', 'guide']):
                return f"{query} documentation"
            return query
        
        return query
    
    def get_search_hints(self, expansion_data: Dict[str, Any]) -> Dict[str, Any]:
        """Получение подсказок для поисковой системы"""
        
        hints = {
            'use_multiple_sources': len(expansion_data.get('sub_queries', [])) > 1,
            'prioritize_fresh_content': expansion_data.get('time_context', {}).get('search_period') == 'recent',
            'localize_results': expansion_data.get('geo_context') is not None,
            'deep_search_required': expansion_data.get('search_strategy') == 'research',
            'quick_answer_sufficient': expansion_data.get('search_strategy') == 'quick'
        }
        
        return hints