# Text-to-SQL агент по рынку квартир (CS205)

Вопрос на русском → поиск схемы и примеров в ChromaDB → LLM → SELECT в MySQL → таблица и пояснение.

## Данные
Объявления о продаже квартир с house.kg (8821 строка, 60 колонок; после очистки 8743 объявления). CSV в репозиторий не включён.

## ER-диаграмма
```mermaid
erDiagram
    locations |o--o{ listings : location_id
    residential_complexes |o--o{ listings : complex_id
    listings ||--o| listing_descriptions : listing_id
    listings ||--o{ listing_amenities : listing_id
    listings ||--o{ listing_security : listing_id
    listings ||--o{ listing_documents : listing_id
    locations { int location_id PK
        string address UK
        string district
        decimal latitude
        decimal longitude }
    residential_complexes { int complex_id PK
        string name
        string complex_class
        string build_status }
    listings { int listing_id PK
        string listing_code UK
        int location_id FK
        int complex_id FK
        int rooms
        decimal area
        int price_usd
        string condition_state
        string house_type }
    listing_descriptions { int listing_id PK, FK
        text description }
    listing_amenities { int listing_id PK, FK
        string amenity PK }
    listing_security { int listing_id PK, FK
        string security_feature PK }
    listing_documents { int listing_id PK, FK
        string document_type PK }
```
В `listings` показаны основные поля, полный список в `schema.sql`.

## Бизнес-задачи
1. Где квадратный метр дороже и дешевле? (`v_district_prices`)
2. Какие квартиры дешевле аналогов (район, комнаты, ремонт)? (`sp_find_deals`)
3. Как состояние и материал дома влияют на цену? (`sp_price_factors`)
4. Сколько стоит класс ЖК и готовность дома? (`v_complex_class_prices`)

## Запуск
1. `pip install -r requirements.txt` (LLM: Gemini, Anthropic, OpenAI, Groq или xAI Grok, выбор в `.env`)
2. Выполнить `schema.sql` в MySQL Workbench (**пересоздаёт базу**).
3. Скопировать `.env.example` в `.env`, указать пароль MySQL и API-ключ.
4. `python etl.py "путь/к/файлу.csv"`
5. Открыть `agent.ipynb` и выполнить все ячейки.

## Веб-интерфейс
`streamlit run app.py` (после шагов 1-4 выше; LLM нужна только первой вкладке).

| Вкладка | Что делает |
|---|---|
| Вопрос агенту | Text-to-SQL агент; под результатом автоматически строится график (столбцы, гистограмма или карта, смотря на форму таблицы) и показывается SQL |
| Аудит цены | Вы вводите район, комнаты, площадь, ремонт, материал и цену из объявления. Система находит аналоги в базе (при нехватке расширяет критерии), считает медиану и квартили цены за м² и выдаёт вердикт: ниже рынка, в пределах рынка, выше рынка, сильно завышена. Работает без LLM, на чистом SQL и статистике |
| Карта цен | Средняя цена за м² по районам Бишкека на карте, с фильтром по числу комнат |

Файлы: `app.py` (интерфейс), `ui.py` (оформление: CSS и компоненты в стиле Golden Climate, палитра задана в начале файла), `audit.py` (логика аудита), `charts.py` (графики и карты), `agent_core.py` (код агента из ноутбука), `.streamlit/config.toml` (тема), `static/bg_main.jpg` и `static/bg_side.jpg` (фоновые фото: основной фон и боковая панель; чтобы поменять, замените файлы с теми же именами).

## Ограничения
- Аудит сравнивает только по району, комнатам, ремонту и материалу дома. Этаж, год и инфраструктура не учитываются.
- Для фона карты браузер подгружает плитки с carto.com, нужен интернет.
- Цены в объявлениях это цены предложения, а не сделок.
- Репосты с разными кодами объявления не удаляются (около 335 похожих записей).
- Телефоны в описаниях маскируются регулярным выражением, оно может пропустить нестандартный формат.
