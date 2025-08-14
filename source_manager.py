"""
Менеджер источников данных для умной поисковой системы

Управляет различными источниками информации:
- DuckDuckGo для общего поиска
- Wikipedia для энциклопедических данных
- Специализированные источники для технических тем
- Новостные агрегаторы
"""

import logging
import asyncio
from typing import Dict, List, Any, Optional, Tuple
from duckduckgo_search import DDGS


class SearchResult:
    """Результат поиска из одного источника"""
    
    def __init__(self, title: str, content: str, url: str, source: str, 
                 relevance_score: float = 0.0, published_date: Optional[str] = None):
        self.title = title
        self.content = content
        self.url = url
        self.source = source
        self.relevance_score = relevance_score
        self.published_date = published_date
        self.quality_score = 0.0
        self.is_duplicate = False
    
    def to_dict(self) -> Dict[str, Any]:
        """Преобразование в словарь"""
        return {
            'title': self.title,
            'content': self.content,
            'url': self.url,
            'source': self.source,
            'relevance_score': self.relevance_score,
            'quality_score': self.quality_score,
            'published_date': self.published_date,
            'is_duplicate': self.is_duplicate
        }


class SourceManager:
    """Менеджер различных источников данных"""
    
    def __init__(self):
        """Инициализация менеджера источников"""
        
        # Настройка источников
        self.sources = {
            'duckduckgo': {
                'enabled': True,
                'priority': 1,
                'max_results': 8,
                'timeout': 10
            },

        }
        
        # Качество источников (доверительный рейтинг)
        self.source_quality = {
            'wikipedia.org': 0.9,
            'github.com': 0.8,
            'stackoverflow.com': 0.8,
            'python.org': 0.9,
            'mozilla.org': 0.8,
            'cbr.ru': 0.9,  # ЦБ РФ
            'ria.ru': 0.7,
            'tass.ru': 0.7,
            'interfax.ru': 0.7,
            'bbc.com': 0.8,
            'reuters.com': 0.8
        }
        
        logging.info("Менеджер источников инициализирован")
    
    def multi_source_search(self, query: str, expansion_data: Dict[str, Any]) -> List[SearchResult]:
        """Поиск по нескольким источникам"""
        
        search_strategy = expansion_data.get('search_strategy', 'general')
        priority_sources = expansion_data.get('priority_sources', [])
        
        # Определяем, какие источники использовать
        active_sources = self._select_sources(search_strategy, priority_sources)
        
        logging.info(f"Поиск по {len(active_sources)} источникам: {', '.join(active_sources)}")
        
        # Выполняем поиск последовательно
        all_results = []
        
        for source in active_sources:
            try:
                if source == 'duckduckgo':
                    results = self._search_duckduckgo(query, expansion_data)
                    all_results.extend(results)
            except Exception as e:
                logging.warning(f"Ошибка поиска в источнике {source}: {e}")
                continue
        
        # Обрабатываем результаты
        processed_results = self._process_results(all_results, query, expansion_data)
        
        logging.info(f"Найдено {len(processed_results)} результатов после обработки")
        
        return processed_results
    
    def _select_sources(self, strategy: str, priority_sources: List[str]) -> List[str]:
        """Выбор источников на основе стратегии поиска"""
        
        if strategy == 'quick':
            return ['duckduckgo']
        
        elif strategy == 'technical':
            return ['duckduckgo']
        
        elif strategy == 'research':
            return ['duckduckgo']
        
        elif strategy == 'news':
            return ['duckduckgo']  # DuckDuckGo хорошо находит новости
        
        else:  # general
            return ['duckduckgo']
    
    def _search_duckduckgo(self, query: str, expansion_data: Dict[str, Any]) -> List[SearchResult]:
        """Поиск через DuckDuckGo"""
        
        results = []
        max_results = self.sources['duckduckgo']['max_results']
        
        try:
            # Оптимизируем запрос
            optimized_query = self._optimize_query_for_ddg(query, expansion_data)
            
            # Выполняем поиск
            with DDGS() as ddgs:
                search_results = list(ddgs.text(optimized_query, max_results=max_results))
            
            # Обрабатываем результаты
            for result in search_results:
                search_result = SearchResult(
                    title=result.get('title', ''),
                    content=result.get('body', ''),
                    url=result.get('href', ''),
                    source='duckduckgo'
                )
                
                # Вычисляем качество источника
                search_result.quality_score = self._calculate_source_quality(search_result.url)
                
                results.append(search_result)
            
            logging.info(f"DuckDuckGo: найдено {len(results)} результатов")
            
        except Exception as e:
            logging.error(f"Ошибка поиска DuckDuckGo: {e}")
        
        return results
    

    
    def _optimize_query_for_ddg(self, query: str, expansion_data: Dict[str, Any]) -> str:
        """Оптимизация запроса для DuckDuckGo"""
        
        optimized = query
        
        # Добавляем географический контекст
        if expansion_data.get('geo_context'):
            geo_location = expansion_data['geo_context']['search_location']
            optimized = f"{query} {geo_location}"
        
        # Добавляем временной контекст
        if expansion_data.get('time_context'):
            time_pattern = expansion_data['time_context']['pattern']
            if time_pattern in ['сегодня', 'последние', 'актуальные']:
                optimized = f"{query} latest news"
        
        # Для технических запросов
        if expansion_data.get('search_strategy') == 'technical':
            optimized = f"{query} documentation tutorial"
        
        return optimized
    

    
    def _calculate_source_quality(self, url: str) -> float:
        """Вычисление качества источника по URL"""
        
        if not url:
            return 0.3
        
        # Проверяем известные качественные источники
        for domain, quality in self.source_quality.items():
            if domain in url:
                return quality
        
        # Базовая оценка по доменам
        if url.endswith('.edu') or url.endswith('.gov'):
            return 0.8
        elif url.endswith('.org'):
            return 0.7
        elif url.endswith('.com'):
            return 0.5
        else:
            return 0.4
    
    def _process_results(self, results: List[SearchResult], query: str, expansion_data: Dict[str, Any]) -> List[SearchResult]:
        """Обработка и ранжирование результатов"""
        
        if not results:
            return []
        
        # Удаляем дубликаты
        unique_results = self._remove_duplicates(results)
        
        # Вычисляем релевантность
        for result in unique_results:
            result.relevance_score = self._calculate_relevance(result, query, expansion_data)
        
        # Сортируем по комбинированной оценке
        sorted_results = sorted(unique_results, 
                              key=lambda x: x.relevance_score * x.quality_score, 
                              reverse=True)
        
        # Ограничиваем количество результатов
        return sorted_results[:10]
    
    def _remove_duplicates(self, results: List[SearchResult]) -> List[SearchResult]:
        """Удаление дубликатов"""
        
        seen_urls = set()
        seen_titles = set()
        unique_results = []
        
        for result in results:
            # Проверяем URL
            if result.url in seen_urls:
                result.is_duplicate = True
                continue
            
            # Проверяем похожие заголовки
            title_words = set(result.title.lower().split())
            is_similar_title = False
            
            for seen_title in seen_titles:
                seen_words = set(seen_title.lower().split())
                if len(title_words & seen_words) / max(len(title_words), len(seen_words)) > 0.8:
                    is_similar_title = True
                    break
            
            if is_similar_title:
                result.is_duplicate = True
                continue
            
            # Добавляем в уникальные
            seen_urls.add(result.url)
            seen_titles.add(result.title)
            unique_results.append(result)
        
        logging.info(f"Удалено {len(results) - len(unique_results)} дубликатов")
        
        return unique_results
    
    def _calculate_relevance(self, result: SearchResult, query: str, expansion_data: Dict[str, Any]) -> float:
        """Вычисление релевантности результата"""
        
        relevance_score = 0.0
        query_words = set(query.lower().split())
        
        # Проверяем заголовок
        title_words = set(result.title.lower().split())
        title_match = len(query_words & title_words) / len(query_words) if query_words else 0
        relevance_score += title_match * 0.4
        
        # Проверяем содержимое
        content_words = set(result.content.lower().split())
        content_match = len(query_words & content_words) / len(query_words) if query_words else 0
        relevance_score += content_match * 0.3
        
        # Бонус за источник
        if result.source == 'wikipedia':
            relevance_score += 0.1  # Wikipedia обычно очень релевантна
        
        # Учитываем расширенные запросы
        if expansion_data.get('expanded_queries'):
            for expanded_query in expansion_data['expanded_queries'][1:3]:  # Берем первые 2
                expanded_words = set(expanded_query.lower().split())
                expanded_match = len(expanded_words & (title_words | content_words)) / len(expanded_words) if expanded_words else 0
                relevance_score += expanded_match * 0.1
        
        return min(relevance_score, 1.0)  # Ограничиваем максимумом 1.0
    
    def get_source_stats(self) -> Dict[str, Any]:
        """Получение статистики источников"""
        
        return {
            'available_sources': list(self.sources.keys()),
            'enabled_sources': [name for name, config in self.sources.items() if config['enabled']],
            'source_quality_ratings': len(self.source_quality),
            'configuration': self.sources
        }