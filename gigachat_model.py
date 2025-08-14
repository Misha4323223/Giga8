import os
import requests
import json
import uuid
import time
import logging
from datetime import datetime, timedelta
from search_service import SearchService
from semantic_analyzer import SemanticAnalyzer, RequestType, IntentMode
from vector_memory import VectorMemory

class GigaChatModel:
    def __init__(self):
        self.api_key = os.environ.get("GIGACHAT_API_KEY")
        self.access_token = None
        self.token_expires_at = None
        self.base_url = "https://gigachat.devices.sberbank.ru/api/v1"
        
        # Инициализируем сервис поиска и семантический анализатор
        self.search_service = SearchService()
        self.semantic_analyzer = SemanticAnalyzer()
        
        # Инициализируем векторную память
        self.vector_memory = VectorMemory()
        
        if not self.api_key:
            logging.error("GIGACHAT_API_KEY не найден в переменных окружения")
            self.model_loaded = False
        else:
            logging.info("Инициализация GigaChat...")
            self.model_loaded = True
            self._get_access_token()
    
    def _get_access_token(self):
        """Получение токена доступа для GigaChat API"""
        try:
            url = "https://ngw.devices.sberbank.ru:9443/api/v2/oauth"
            
            headers = {
                'Content-Type': 'application/x-www-form-urlencoded',
                'Accept': 'application/json',
                'RqUID': str(uuid.uuid4()),
                'Authorization': f'Basic {self.api_key}'
            }
            
            data = {
                'scope': 'GIGACHAT_API_PERS'
            }
            
            response = requests.post(url, headers=headers, data=data, verify=False)
            
            if response.status_code == 200:
                token_data = response.json()
                self.access_token = token_data['access_token']
                # Токен действует 30 минут
                self.token_expires_at = datetime.now() + timedelta(minutes=25)
                logging.info("GigaChat токен получен успешно")
                return True
            else:
                logging.error(f"Ошибка получения токена: {response.status_code} - {response.text}")
                return False
                
        except Exception as e:
            logging.error(f"Ошибка при получении токена GigaChat: {str(e)}")
            return False
    
    def _ensure_valid_token(self):
        """Проверка и обновление токена при необходимости"""
        if not self.access_token or (self.token_expires_at and datetime.now() >= self.token_expires_at):
            return self._get_access_token()
        return True
    
    def generate_response(self, user_message, chat_history=None, kandinsky_service=None):
        """Генерация ответа от GigaChat с семантическим анализом и интеллектуальной обработкой"""
        
        # **НОВИНКА: Проверка команд управления памятью**
        if hasattr(self, 'vector_memory') and self.vector_memory:
            if self.vector_memory.facts_cache.is_memory_command(user_message):
                memory_response = self.vector_memory.facts_cache.handle_memory_command(user_message)
                if memory_response:
                    return memory_response
        
        if not self.model_loaded:
            return "Ошибка: GigaChat API не настроен. Проверьте API ключ."
        
        if not self._ensure_valid_token():
            return "Ошибка авторизации в GigaChat. Проверьте API ключ."
        
        # ЭТАП 1: Семантический анализ запроса
        analysis = self.semantic_analyzer.analyze(user_message, chat_history)
        logging.info(f"Семантический анализ: {self.semantic_analyzer.get_analysis_summary(analysis)}")
        
        # **КРИТИЧЕСКОЕ ИСПРАВЛЕНИЕ: Проверка Intent Mode для изображений**
        if analysis.request_type == RequestType.IMAGE and analysis.intent_mode == IntentMode.DISCUSSION:
            logging.info(f"Обнаружен DISCUSSION режим для изображений - переходим к обсуждению вариантов")
            return self._handle_image_discussion(user_message, analysis)
        
        # ЭТАП 2: Адаптируем стратегию на основе анализа
        adapted_strategy = self._adapt_processing_strategy(analysis, user_message, chat_history)
        
        # ЭТАП 3: Выполняем обработку согласно стратегии
        response = self._execute_strategy(adapted_strategy, user_message, chat_history, kandinsky_service, analysis)
        
        # ЭТАП 4: Сохраняем взаимодействие в векторную память
        self._save_to_memory(user_message, response, analysis)
        
        return response
    
    def _adapt_processing_strategy(self, analysis, user_message, chat_history):
        """Адаптация стратегии обработки на основе семантического анализа"""
        strategy = {
            'type': analysis.request_type,
            'priority': analysis.priority,
            'confidence': analysis.confidence,
            'system_prompt': analysis.system_prompt_adaptation,
            'context_weight': analysis.context_relevance,
            'entities': analysis.entities,
            'keywords': analysis.keywords,
            'processing_hints': []
        }
        
        # Добавляем специфичные подсказки для обработки
        if analysis.request_type == RequestType.INFORMATION_SEARCH:
            strategy['processing_hints'].extend([
                'force_search',  # Принудительно активируем поиск
                'structure_response',  # Структурируем ответ
                'cite_sources'  # Указываем источники
            ])
        elif analysis.request_type == RequestType.IMAGE:
            # **Этап 5: Intent Mode логика для изображений**
            if analysis.intent_mode == IntentMode.DISCUSSION:
                strategy['processing_hints'].extend([
                    'discuss_image_concepts',  # Обсуждать концепции изображения
                    'suggest_styles',  # Предлагать стили
                    'ask_clarifications',  # Задавать уточняющие вопросы
                    'no_direct_generation'  # НЕ генерировать сразу
                ])
            elif analysis.intent_mode == IntentMode.EXECUTION:
                strategy['processing_hints'].extend([
                    'analyze_description',  # Анализируем описание
                    'enhance_prompt',  # Улучшаем промпт
                    'generate_image_directly',  # Прямая генерация
                    'artistic_mode'  # Художественный режим
                ])
            else:  # HYBRID режим
                strategy['processing_hints'].extend([
                    'clarify_intent',  # Уточнить намерения
                    'offer_options'  # Предложить варианты
                ])
        elif analysis.request_type == RequestType.TECHNICAL_HELP:
            strategy['processing_hints'].extend([
                'technical_mode',  # Технический режим
                'step_by_step',  # Пошаговые инструкции
                'code_examples'  # Примеры кода
            ])
        elif analysis.confidence > 0.7:  # Высокая уверенность в анализе
            strategy['processing_hints'].append('confident_processing')
        
        # **Универсальная логика Intent Mode для всех типов запросов**
        if analysis.intent_mode == IntentMode.DISCUSSION:
            strategy['processing_hints'].extend([
                'discussion_mode',  # Режим обсуждения
                'suggest_options',  # Предлагать варианты
                'encourage_questions'  # Поощрять вопросы
            ])
        elif analysis.intent_mode == IntentMode.HYBRID:
            strategy['processing_hints'].extend([
                'clarify_user_intent',  # Уточнить намерения пользователя
                'offer_both_options'  # Предложить оба варианта
            ])
        
        # Добавляем intent_mode в стратегию для последующего использования
        strategy['intent_mode'] = analysis.intent_mode
        strategy['intent_confidence'] = analysis.intent_confidence
        
        return strategy
    
    def _execute_strategy(self, strategy, user_message, chat_history, kandinsky_service, analysis):
        """Выполнение стратегии обработки запроса"""
        
        # Принудительный поиск для информационных запросов
        if strategy['type'] == RequestType.INFORMATION_SEARCH or 'force_search' in strategy['processing_hints']:
            search_result = self._smart_search(user_message, analysis)
            if search_result:
                return self._get_gigachat_response(user_message, chat_history, search_result, strategy)
        
        # Получаем предварительный ответ для анализа интентов GigaChat
        preliminary_response = self._get_gigachat_response(user_message, chat_history, None, strategy)
        
        # Проверяем, хочет ли GigaChat поискать информацию в интернете
        if "ИЩУИНФОРМАЦИЮ:" in preliminary_response:
            # Извлекаем поисковый запрос из ответа GigaChat
            search_query = self._extract_search_query_from_response(preliminary_response)
            logging.info(f"GigaChat решил поискать информацию: {search_query}")
            
            # Подготавливаем контекст пользователя для умного поиска
            user_context = self._prepare_user_search_context()
            
            # Выполняем поиск с контекстом
            search_result = self.search_service.search(search_query, None, user_context)
            
            if search_result:
                # Добавляем задержку чтобы избежать rate limiting
                time.sleep(2)
                # Получаем финальный ответ от GigaChat с результатами поиска
                final_response = self._get_gigachat_response(user_message, chat_history, search_result)
                
                # Проверяем на генерацию изображения в финальном ответе
                if ("ГЕНЕРИРУЮ_ИЗОБРАЖЕНИЕ:" in final_response and kandinsky_service):
                    return self._handle_image_generation(final_response, user_message, kandinsky_service)
                
                return final_response
            else:
                # Если поиск не удался, возвращаем ответ без поиска
                return "К сожалению, не удалось получить актуальную информацию из интернета."
        
        # Проверяем, содержит ли ответ GigaChat указание на создание изображения
        if ("ГЕНЕРИРУЮ_ИЗОБРАЖЕНИЕ:" in preliminary_response and kandinsky_service):
            return self._handle_image_generation(preliminary_response, user_message, kandinsky_service)
        
        # Возвращаем обычный текстовый ответ
        return preliminary_response
    
    def _smart_search(self, user_message, analysis):
        """Умный поиск на основе семантического анализа"""
        # Формируем оптимизированный поисковый запрос
        search_query = self._optimize_search_query(user_message, analysis)
        
        logging.info(f"Семантически оптимизированный поиск: {search_query}")
        
        # Подготавливаем контекст пользователя для умного поиска
        user_context = self._prepare_user_search_context()
        
        # Выполняем поиск с передачей семантического анализа и контекста
        return self.search_service.search(search_query, analysis, user_context)
    
    def _prepare_user_search_context(self):
        """Подготовка пользовательского контекста для поиска"""
        context = {}
        
        # Добавляем предпочтения пользователя из векторной памяти
        if hasattr(self, 'vector_memory') and self.vector_memory:
            try:
                preferences = self.vector_memory.get_user_preferences()
                if preferences:
                    context['user_interests'] = preferences.get('interests', [])
                    context['preferred_sources'] = preferences.get('preferred_sources', [])
                    context['language_preference'] = preferences.get('language_preference', 'ru')
            except:
                pass  # Не критично, если не удалось получить предпочтения
        
        return context
    
    def _optimize_search_query(self, user_message, analysis):
        """Оптимизация поискового запроса на основе семантического анализа"""
        # Берем ключевые слова из анализа
        key_terms = analysis.keywords[:3]  # Топ-3 ключевых слова
        
        # Добавляем сущности
        entities = []
        for entity in analysis.entities:
            if ':' in entity:
                entities.append(entity.split(':', 1)[1])
        
        # Комбинируем для поискового запроса
        query_parts = key_terms + entities[:2]
        optimized_query = ' '.join(query_parts) if query_parts else user_message
        
        # Ограничиваем длину
        if len(optimized_query) > 100:
            optimized_query = optimized_query[:100]
            
        return optimized_query
    
    def _save_to_memory(self, user_message: str, response, analysis):
        """Сохранение взаимодействия в векторную память"""
        try:
            # Обрабатываем разные типы ответов
            if isinstance(response, dict):
                # Если ответ - словарь (изображение), извлекаем текстовое сообщение
                clean_response = response.get('message', str(response))
            else:
                # Обычный строковый ответ
                clean_response = str(response)
                # Извлекаем только текстовую часть ответа (без изображений)
                if "Изображение:" in clean_response:
                    clean_response = clean_response.split("Изображение:")[0].strip()
            
            # Сохраняем в память
            memory_id = self.vector_memory.add_memory(user_message, clean_response, analysis)
            logging.info(f"Взаимодействие сохранено в память: {memory_id}")
            
        except Exception as e:
            logging.error(f"Ошибка при сохранении в память: {e}")
    
    def get_memory_stats(self):
        """Получение статистики векторной памяти"""
        return self.vector_memory.get_memory_stats()
    
    def _get_gigachat_response(self, user_message, chat_history=None, search_result=None, strategy=None):
        """Получение ответа непосредственно от GigaChat API с семантической адаптацией"""
        try:
            # Подготавливаем сообщения для API с учетом стратегии
            messages = self._prepare_messages(user_message, chat_history, search_result, strategy)
            
            url = f"{self.base_url}/chat/completions"
            
            headers = {
                'Content-Type': 'application/json',
                'Accept': 'application/json',
                'Authorization': f'Bearer {self.access_token}'
            }
            
            payload = {
                "model": "GigaChat",
                "messages": messages,
                "temperature": 0.7,
                "max_tokens": 512,
                "n": 1,
                "stream": False,
                "update_interval": 0
            }
            
            response = requests.post(url, headers=headers, json=payload, verify=False)
            
            if response.status_code == 200:
                result = response.json()
                if 'choices' in result and len(result['choices']) > 0:
                    ai_response = result['choices'][0]['message']['content'].strip()
                    
                    # Если был поиск, источники уже включены в ответ ИИ
                    return ai_response
                else:
                    return "Не удалось получить ответ от GigaChat."
            else:
                logging.error(f"Ошибка GigaChat API: {response.status_code} - {response.text}")
                return f"Ошибка API GigaChat: {response.status_code}"
                
        except Exception as e:
            logging.error(f"Ошибка при обращении к GigaChat: {str(e)}")
            return "Произошла ошибка при генерации ответа. Попробуйте еще раз."
    
    def _extract_search_query_from_response(self, response):
        """Извлечение поискового запроса из ответа GigaChat"""
        if "ИЩУИНФОРМАЦИЮ:" in response:
            # Извлекаем текст после маркера
            parts = response.split("ИЩУИНФОРМАЦИЮ:")
            if len(parts) > 1:
                query = parts[1].strip()
                # Убираем лишние символы и возвращаем запрос
                return query.strip('.,!"\n ')
        
        # Если маркер не найден, возвращаем пустую строку
        return ""
    
    def _handle_image_generation(self, response, original_message, kandinsky_service):
        """Обработка генерации изображения"""
        # Извлекаем описание из ответа GigaChat
        image_prompt = self._extract_image_description_from_response(response, original_message)
        logging.info(f"GigaChat решил создать изображение: {image_prompt}")
        
        image_result = kandinsky_service.generate_image(image_prompt)
        
        if image_result['success']:
            return {
                'type': 'image',
                'message': image_result['message'],
                'image_data': image_result['image_data'],
                'prompt': image_result['prompt'],
                'service': image_result['service']
            }
        else:
            return f"Не удалось создать изображение: {image_result['message']}"
    
    def _extract_image_description_from_response(self, response, original_message):
        """Извлечение описания изображения из ответа GigaChat"""
        if "ГЕНЕРИРУЮ_ИЗОБРАЖЕНИЕ:" in response:
            # Извлекаем текст после маркера
            parts = response.split("ГЕНЕРИРУЮ_ИЗОБРАЖЕНИЕ:")
            if len(parts) > 1:
                description = parts[1].strip()
                # Убираем лишние символы и возвращаем описание
                return description.strip('.,!"\n ')
        
        # Если маркер не найден, используем исходное сообщение как fallback
        return original_message
    
    def _prepare_messages(self, user_message, chat_history=None, search_result=None, strategy=None):
        """Подготовка сообщений для GigaChat API с семантической адаптацией"""
        messages = []
        
        # **УЛУЧШЕНИЕ #1: Получаем релевантный контекст из памяти**
        relevant_context = ""
        
        if hasattr(self, 'vector_memory') and self.vector_memory:
            relevant_context = self.vector_memory.get_relevant_context(user_message, max_context_length=400)
        
        # Базовое системное сообщение с учетом поиска и возможностей генерации изображений
        system_content = """Ты AI-ассистент с возможностями поиска в интернете и генерации изображений через Kandinsky 3.0.

У тебя есть 3 основные возможности:

1. ПОИСК АКТУАЛЬНОЙ ИНФОРМАЦИИ:
   ОБЯЗАТЕЛЬНО используй поиск для любых запросов о:
   - Новых версиях продуктов (GPT-5, Claude, Gemini)
   - Актуальных событиях, новостях, курсах валют
   - Определениях современных технологий и терминов
   - Свежих данных и фактах
   
   Формат: "ИЩУИНФОРМАЦИЮ: [конкретный поисковый запрос на английском]"
   
   ВАЖНЫЕ ПРИМЕРЫ:
   - "что такое GPT-5" → ИЩУИНФОРМАЦИЮ: GPT-5 latest information
   - "расскажи про GPT-5" → ИЩУИНФОРМАЦИЮ: GPT-5 features release date
   - "последняя информация про GPT-5" → ИЩУИНФОРМАЦИЮ: GPT-5 current status
   - "курс доллара" → ИЩУИНФОРМАЦИЮ: USD exchange rate today
   - "погода в Москве" → ИЩУИНФОРМАЦИЮ: weather Moscow today

2. ГЕНЕРАЦИЯ ИЗОБРАЖЕНИЙ:
   - Запросы на совет/варианты → отвечай текстом с предложениями
   - Конкретные запросы на создание → используй "ГЕНЕРИРУЮ_ИЗОБРАЖЕНИЕ: [детальное описание]"

3. ОБЫЧНЫЕ ОТВЕТЫ:
   Для остальных вопросов отвечай на основе своих знаний.

ВАЖНО: 
- НЕ говори "у меня нет доступа к интернету" - у тебя есть поиск!
- НЕ говори "не могу генерировать изображения" - ты можешь!
- Сначала определи тип запроса, потом действуй соответственно.

Отвечай на русском языке кратко и по существу.

**ПЕРСОНАЛЬНАЯ ИНФОРМАЦИЯ О ПОЛЬЗОВАТЕЛЕ:**"""
        
        # **УЛУЧШЕНИЕ #2: Добавляем персональные факты из быстрого кэша**
        facts_context = ""
        if hasattr(self, 'vector_memory') and self.vector_memory:
            facts_context = self.vector_memory.facts_cache.get_facts_context(max_length=250)
        
        system_content += f"""
{facts_context}"""
            
        # **УЛУЧШЕНИЕ #3: Добавляем релевантный контекст**
        if relevant_context:
            system_content += f"""

**РЕЛЕВАНТНЫЙ КОНТЕКСТ ИЗ ПРЕДЫДУЩИХ ДИАЛОГОВ:**
{relevant_context}

Используй этот контекст для более персонализированных и точных ответов."""
        
        # **Этап 6: Адаптация промптов под Intent Mode**
        if strategy:
            intent_mode = strategy.get('intent_mode', IntentMode.EXECUTION)
            request_type = strategy.get('type', RequestType.CONVERSATION)
            
            if intent_mode == IntentMode.DISCUSSION:
                system_content += f"""

=== РЕЖИМ ОБСУЖДЕНИЯ ===
Пользователь НЕ готов к немедленному действию. Твоя задача:
- Обсуждать варианты и возможности
- Задавать уточняющие вопросы
- Предлагать альтернативы
- НЕ выполнять прямые действия (поиск/генерацию) без явного подтверждения
- Помогать пользователю определиться с выбором

Примеры обсуждения для изображений:
- "Какой стиль изображения вы предпочитаете?"
- "Рассмотрим несколько вариантов композиции..."
- "Что именно вы хотели бы видеть на изображении?"

Для поиска:
- "Какие именно аспекты этой темы вас интересуют?"
- "Хотели бы узнать про текущую ситуацию или историческую справку?"
"""
            elif intent_mode == IntentMode.EXECUTION:
                system_content += f"""

=== РЕЖИМ ИСПОЛНЕНИЯ ===
Пользователь готов к немедленному действию. Действуй решительно:
- Выполняй запрос без лишних вопросов
- Используй доступные инструменты (поиск/генерацию)
- Предоставляй конкретные результаты
- Минимум обсуждения, максимум действия
"""
            elif intent_mode == IntentMode.HYBRID:
                system_content += f"""

=== ГИБРИДНЫЙ РЕЖИМ ===
Намерения пользователя неясны. Уточни и предложи варианты:
- "Хотите обсудить варианты или сразу перейти к действию?"
- "Могу рассказать подробнее или сразу выполнить запрос?"
- Предложи оба пути: обсуждение И исполнение
"""
        
        # Адаптируем системный промпт на основе семантической стратегии
        if strategy and strategy.get('system_prompt'):
            system_content = f"{system_content}\n\n{strategy['system_prompt']}"
        
        # Добавляем релевантный контекст из векторной памяти
        relevant_context = self.vector_memory.get_relevant_context(user_message)
        if relevant_context:
            system_content = f"{system_content}\n\nРелевантный контекст из предыдущих диалогов: {relevant_context}"
        
        # Добавляем предпочтения пользователя
        user_preferences = self.vector_memory.get_user_preferences()
        if user_preferences.get('communication_style') == 'formal':
            system_content += "\n\nПользователь предпочитает формальный стиль общения."
        elif user_preferences.get('communication_style') == 'casual':
            system_content += "\n\nПользователь предпочитает неформальный стиль общения."
        
        if search_result:
            system_content = """ВАЖНО! Тебе предоставлены АКТУАЛЬНЫЕ данные из интернета по запросу пользователя.

ОБЯЗАТЕЛЬНЫЕ ИНСТРУКЦИИ:
1. Используй ТОЛЬКО предоставленные данные из поиска для ответа
2. НЕ добавляй информацию из твоих знаний
3. НЕ говори "официальной информации нет" если в поиске есть данные
4. Отвечай основываясь исключительно на найденной информации
5. Если есть конкретные факты в поиске - приводи их

Отвечай на русском языке, структурированно и информативно."""
        
        messages.append({
            "role": "system",
            "content": system_content
        })
        
        # Добавляем историю чата (последние 10 сообщений)
        if chat_history:
            recent_history = chat_history[-10:] if len(chat_history) > 10 else chat_history
            
            for message in recent_history:
                if message['role'] == 'user':
                    messages.append({
                        "role": "user",
                        "content": message['content']
                    })
                elif message['role'] == 'assistant':
                    messages.append({
                        "role": "assistant",
                        "content": message['content']
                    })
        
        # Формируем текущее сообщение
        current_message = user_message
        if search_result:
            current_message = f"Пользователь спрашивает: {user_message}\n\n=== АКТУАЛЬНЫЕ ДАННЫЕ ИЗ ИНТЕРНЕТА ===\n{search_result}\n\n=== ИНСТРУКЦИЯ ===\nОтветь на вопрос пользователя, используя ТОЛЬКО предоставленную выше актуальную информацию. Не упоминай ограничения доступа к интернету - у тебя есть свежие данные!"
        
        messages.append({
            "role": "user",
            "content": current_message
        })
        
        return messages
    
    def get_status(self):
        """Получение статуса модели"""
        if not self.model_loaded:
            return {
                'status': 'error',
                'message': 'API ключ не настроен'
            }
        
        if not self.access_token:
            return {
                'status': 'loading',
                'message': 'Получение токена доступа...'
            }
        
        return {
            'status': 'ready',
            'message': 'GigaChat готов к работе',
            'model': 'GigaChat API'
        }
    
    def _handle_image_discussion(self, user_message, analysis):
        """Обработка запросов изображений в режиме DISCUSSION"""
        
        # Специальный промпт для обсуждения концепций изображений
        discussion_prompt = f"""Пользователь запросил создание изображения, но просит рассмотреть ВАРИАНТЫ концепций.

ЗАПРОС: {user_message}

ИНСТРУКЦИЯ: 
1. НЕ создавай изображение сразу
2. Предложи 3-5 различных концептуальных вариантов/идей 
3. Опиши каждый вариант детально (стиль, композиция, цветовая палитра)
4. Спроси у пользователя, какой вариант ему больше нравится
5. Будь креативным и предложи разнообразные подходы

Сфокусируйся на ОБСУЖДЕНИИ концепций, а не на генерации изображения."""
        
        try:
            messages = [
                {
                    "role": "system",
                    "content": discussion_prompt
                },
                {
                    "role": "user", 
                    "content": user_message
                }
            ]
            
            headers = {
                'Authorization': f'Bearer {self.access_token}',
                'Content-Type': 'application/json'
            }
            
            payload = {
                "model": "GigaChat",
                "messages": messages,
                "temperature": 0.8,  # Более высокая температура для креативности
                "max_tokens": 2000
            }
            
            response = requests.post(
                'https://gigachat.devices.sberbank.ru/api/v1/chat/completions',
                headers=headers,
                json=payload,
                verify=False
            )
            
            if response.status_code == 200:
                result = response.json()
                return result['choices'][0]['message']['content']
            else:
                logging.error(f"Ошибка GigaChat API в режиме обсуждения: {response.status_code}")
                return "Давайте обсудим варианты для вашего изображения. Какой стиль вас интересует больше?"
                
        except Exception as e:
            logging.error(f"Ошибка при обсуждении изображения: {str(e)}")
            return "Давайте обсудим варианты для вашего изображения. Какой стиль вас интересует больше?"