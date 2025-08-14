"""
Умный поисковый движок - главный компонент Фазы 3

Объединяет все компоненты интеллектуального поиска:
- QueryExpander для расширения запросов
- SourceManager для мультисорсного поиска
- ContentFilter для фильтрации и ранжирования
- Интеграция с семантическим анализатором и векторной памятью
"""

import logging
import asyncio
from typing import Dict, List, Any, Optional, Tuple
from datetime import datetime

from query_expander import QueryExpander
from source_manager import SourceManager, SearchResult
from content_filter import ContentFilter


class SmartSearchResult:
    """Результат умного поиска"""
    
    def __init__(self):
        self.query_info = {}
        self.expansion_data = {}
        self.search_results = []
        self.filtered_results = []
        self.aggregated_content = ""
        self.sources_used = []
        self.search_strategy = ""
        self.processing_time = 0.0
        self.confidence_score = 0.0
        self.relevance_score = 0.0
    
    def to_dict(self) -> Dict[str, Any]:
        """Преобразование в словарь для API"""
        return {
            'aggregated_content': self.aggregated_content,
            'sources_used': self.sources_used,
            'search_strategy': self.search_strategy,
            'confidence_score': self.confidence_score,
            'relevance_score': self.relevance_score,
            'processing_time': self.processing_time,
            'results_count': len(self.filtered_results),
            'query_expansion': {
                'expanded_queries': self.expansion_data.get('expanded_queries', []),
                'sub_queries_count': len(self.expansion_data.get('sub_queries', [])),
                'time_context': self.expansion_data.get('time_context'),
                'geo_context': self.expansion_data.get('geo_context'),
                'domain_context': self.expansion_data.get('domain_context')
            }
        }


class SmartSearchEngine:
    """Умный поисковый движок"""
    
    def __init__(self):
        """Инициализация движка"""
        
        # Инициализируем компоненты
        self.query_expander = QueryExpander()
        self.source_manager = SourceManager()
        self.content_filter = ContentFilter()
        
        # Настройки поиска
        self.max_search_time = 15  # Максимальное время поиска в секундах
        self.min_results_for_aggregation = 2
        self.max_aggregated_length = 2000
        
        # Счетчики для аналитики
        self.search_stats = {
            'total_searches': 0,
            'successful_searches': 0,
            'average_processing_time': 0.0,
            'strategies_used': {},
            'sources_performance': {}
        }
        
        logging.info("Умный поисковый движок инициализирован")
    
    def smart_search(self, query: str, semantic_analysis: Any = None, 
                    user_context: Optional[Dict[str, Any]] = None) -> SmartSearchResult:
        """Основная функция умного поиска"""
        
        start_time = datetime.now()
        result = SmartSearchResult()
        
        try:
            # Обновляем статистику
            self.search_stats['total_searches'] += 1
            
            # ЭТАП 1: Расширение запроса
            logging.info("Этап 1: Расширение запроса")
            expansion_context = self._prepare_expansion_context(semantic_analysis, user_context)
            expansion_data = self.query_expander.expand_query(query, expansion_context)
            
            result.expansion_data = expansion_data
            result.search_strategy = expansion_data['search_strategy']
            
            # ЭТАП 2: Мультисорсный поиск
            logging.info(f"Этап 2: Мультисорсный поиск (стратегия: {result.search_strategy})")
            search_results = self.source_manager.multi_source_search(query, expansion_data)
            
            result.search_results = search_results
            result.sources_used = list(set([r.source for r in search_results]))
            
            # ЭТАП 3: Фильтрация и ранжирование
            logging.info("Этап 3: Фильтрация контента")
            filtered_results = self.content_filter.filter_results(search_results, query, expansion_data)
            
            result.filtered_results = filtered_results
            
            # ЭТАП 4: Обработка подзапросов (если есть)
            if expansion_data.get('sub_queries'):
                logging.info("Этап 4: Обработка подзапросов")
                sub_results = self._process_sub_queries(expansion_data['sub_queries'], expansion_data)
                # Добавляем результаты подзапросов к основным
                result.filtered_results.extend(sub_results[:3])  # Ограничиваем количество
            
            # ЭТАП 5: Агрегация контента
            logging.info("Этап 5: Агрегация контента")
            aggregated_content = self._aggregate_content(result.filtered_results, query, expansion_data)
            
            result.aggregated_content = aggregated_content
            
            # ЭТАП 6: Оценка качества результата
            result.confidence_score = self._calculate_confidence_score(result)
            result.relevance_score = self._calculate_relevance_score(result, query)
            
            # Вычисляем время обработки
            processing_time = (datetime.now() - start_time).total_seconds()
            result.processing_time = processing_time
            
            # Обновляем статистику
            self._update_search_stats(result, processing_time)
            
            if result.confidence_score > 0.5:
                self.search_stats['successful_searches'] += 1
            
            logging.info(f"Умный поиск завершен за {processing_time:.2f}с (уверенность: {result.confidence_score:.2f})")
            
            return result
            
        except Exception as e:
            logging.error(f"Ошибка умного поиска: {e}")
            
            # Возвращаем базовый результат с ошибкой
            result.aggregated_content = f"Произошла ошибка при поиске: {str(e)}"
            result.confidence_score = 0.0
            result.processing_time = (datetime.now() - start_time).total_seconds()
            
            return result
    
    def _prepare_expansion_context(self, semantic_analysis: Any, user_context: Optional[Dict[str, Any]]) -> Dict[str, Any]:
        """Подготовка контекста для расширения запроса"""
        
        context = {}
        
        # Добавляем данные семантического анализа
        if semantic_analysis:
            context['entities'] = getattr(semantic_analysis, 'entities', [])
            context['keywords'] = getattr(semantic_analysis, 'keywords', [])
            context['request_type'] = getattr(semantic_analysis, 'request_type', None)
            context['confidence'] = getattr(semantic_analysis, 'confidence', 0.0)
        
        # Добавляем пользовательский контекст
        if user_context:
            context.update(user_context)
        
        return context
    
    def _process_sub_queries(self, sub_queries: List[Dict[str, str]], expansion_data: Dict[str, Any]) -> List[SearchResult]:
        """Обработка подзапросов"""
        
        all_sub_results = []
        
        # Ограничиваем количество подзапросов
        limited_sub_queries = sub_queries[:2]  # Еще меньше для производительности
        
        # Выполняем подзапросы последовательно
        for sub_query_info in limited_sub_queries:
            try:
                sub_query = sub_query_info['query']
                # Создаем упрощенные данные расширения для подзапроса
                sub_expansion_data = {
                    'search_strategy': 'quick',
                    'expanded_queries': [sub_query],
                    'sub_queries': [],  # Не создаем подзапросы для подзапросов
                    'time_context': expansion_data.get('time_context'),
                    'geo_context': expansion_data.get('geo_context')
                }
                
                sub_results = self.source_manager.multi_source_search(sub_query, sub_expansion_data)
                
                # Берем только лучший результат от каждого подзапроса
                if sub_results:
                    best_result = max(sub_results, key=lambda x: x.quality_score)
                    all_sub_results.append(best_result)
                    
            except Exception as e:
                logging.warning(f"Ошибка при обработке подзапроса: {e}")
                continue
        
        logging.info(f"Обработано {len(all_sub_results)} подзапросов")
        
        return all_sub_results
    
    def _aggregate_content(self, results: List[SearchResult], query: str, expansion_data: Dict[str, Any]) -> str:
        """Агрегация контента из результатов поиска"""
        
        if not results:
            return "По вашему запросу не найдено релевантной информации."
        
        # Сортируем результаты по качеству
        sorted_results = sorted(results, key=lambda x: x.quality_score * x.relevance_score, reverse=True)
        
        # Выбираем лучшие результаты для агрегации
        selected_results = sorted_results[:5]  # Топ-5 результатов
        
        aggregated_parts = []
        total_length = 0
        
        for i, result in enumerate(selected_results):
            # Форматируем заголовок и контент
            if result.title:
                part = f"**{result.title}**\n"
            else:
                part = f"**Результат {i+1}**\n"
            
            # Добавляем контент
            content = result.content.strip()
            if len(content) > 300:
                content = content[:300] + "..."
            
            part += content
            
            # Добавляем источник
            if result.url:
                domain = self._extract_domain(result.url)
                part += f"\n*Источник: {domain}*"
            
            # Проверяем лимит длины
            if total_length + len(part) > self.max_aggregated_length:
                break
            
            aggregated_parts.append(part)
            total_length += len(part)
        
        # Объединяем все части
        aggregated_content = "\n\n".join(aggregated_parts)
        
        # Добавляем сводку по источникам
        if len(selected_results) > 1:
            sources = [self._extract_domain(r.url) for r in selected_results if r.url]
            unique_sources = list(set(sources))
            if unique_sources:
                aggregated_content += f"\n\n*Использовано источников: {', '.join(unique_sources[:3])}"
                if len(unique_sources) > 3:
                    aggregated_content += f" и ещё {len(unique_sources) - 3}*"
                else:
                    aggregated_content += "*"
        
        return aggregated_content
    
    def _extract_domain(self, url: str) -> str:
        """Извлечение домена из URL"""
        try:
            from urllib.parse import urlparse
            parsed = urlparse(url)
            domain = parsed.netloc
            
            # Убираем www.
            if domain.startswith('www.'):
                domain = domain[4:]
            
            return domain
        except:
            return "неизвестный источник"
    
    def _calculate_confidence_score(self, result: SmartSearchResult) -> float:
        """Вычисление уверенности в результате поиска"""
        
        confidence = 0.0
        
        # Базовая уверенность от количества результатов
        results_count = len(result.filtered_results)
        if results_count >= 5:
            confidence += 0.3
        elif results_count >= 3:
            confidence += 0.2
        elif results_count >= 1:
            confidence += 0.1
        
        # Уверенность от качества источников
        if result.filtered_results:
            avg_quality = sum(r.quality_score for r in result.filtered_results) / len(result.filtered_results)
            confidence += avg_quality * 0.3
        
        # Бонус за разнообразие источников
        unique_sources = len(result.sources_used)
        if unique_sources >= 2:
            confidence += 0.2
        
        # Бонус за успешное расширение запроса
        expanded_queries = result.expansion_data.get('expanded_queries', [])
        if len(expanded_queries) > 1:
            confidence += 0.1
        
        # Штраф за долгое время обработки
        if result.processing_time > 10:
            confidence -= 0.1
        
        return min(confidence, 1.0)
    
    def _calculate_relevance_score(self, result: SmartSearchResult, query: str) -> float:
        """Вычисление релевантности результата"""
        
        if not result.filtered_results:
            return 0.0
        
        # Средняя релевантность всех результатов
        avg_relevance = sum(r.relevance_score for r in result.filtered_results) / len(result.filtered_results)
        
        # Бонус за наличие высокорелевантных результатов
        high_relevance_count = sum(1 for r in result.filtered_results if r.relevance_score > 0.7)
        relevance_bonus = min(high_relevance_count * 0.1, 0.3)
        
        return min(avg_relevance + relevance_bonus, 1.0)
    
    def _update_search_stats(self, result: SmartSearchResult, processing_time: float):
        """Обновление статистики поиска"""
        
        # Обновляем среднее время обработки
        total_searches = self.search_stats['total_searches']
        current_avg = self.search_stats['average_processing_time']
        new_avg = ((current_avg * (total_searches - 1)) + processing_time) / total_searches
        self.search_stats['average_processing_time'] = new_avg
        
        # Обновляем статистику по стратегиям
        strategy = result.search_strategy
        if strategy not in self.search_stats['strategies_used']:
            self.search_stats['strategies_used'][strategy] = 0
        self.search_stats['strategies_used'][strategy] += 1
        
        # Обновляем статистику по источникам
        for source in result.sources_used:
            if source not in self.search_stats['sources_performance']:
                self.search_stats['sources_performance'][source] = {
                    'usage_count': 0,
                    'total_results': 0,
                    'avg_quality': 0.0
                }
            
            source_stats = self.search_stats['sources_performance'][source]
            source_stats['usage_count'] += 1
            
            # Подсчитываем результаты от этого источника
            source_results = [r for r in result.filtered_results if r.source == source]
            source_stats['total_results'] += len(source_results)
            
            if source_results:
                avg_quality = sum(r.quality_score for r in source_results) / len(source_results)
                # Обновляем скользящее среднее качества
                usage_count = source_stats['usage_count']
                current_avg_quality = source_stats['avg_quality']
                new_avg_quality = ((current_avg_quality * (usage_count - 1)) + avg_quality) / usage_count
                source_stats['avg_quality'] = new_avg_quality
    
    def get_search_stats(self) -> Dict[str, Any]:
        """Получение статистики поиска"""
        return self.search_stats.copy()
    
    def optimize_query_for_fallback(self, query: str, expansion_data: Dict[str, Any]) -> str:
        """Оптимизация запроса для обычного поиска (fallback)"""
        
        # Используем расширенные запросы
        expanded_queries = expansion_data.get('expanded_queries', [query])
        
        # Берем лучший расширенный запрос (первый после оригинального)
        optimized_query = expanded_queries[1] if len(expanded_queries) > 1 else query
        
        # Добавляем контекстную информацию
        if expansion_data.get('geo_context'):
            geo_location = expansion_data['geo_context']['search_location']
            optimized_query = f"{optimized_query} {geo_location}"
        
        if expansion_data.get('time_context'):
            time_pattern = expansion_data['time_context']['pattern']
            if time_pattern in ['сегодня', 'последние', 'актуальные']:
                optimized_query = f"{optimized_query} latest"
        
        return optimized_query