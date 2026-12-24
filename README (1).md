# Text-to-SQL агент по рынку квартир (CS205)

Вопрос на русском → поиск схемы и примеров в ChromaDB → LLM → SELECT в MySQL → таблица и пояснение.

## Данные
Объявления о продаже квартир с house.kg (8821 строка, 60 колонок; после очистки 8743 объявления). Файл `bishkek_apartments.csv` в репозиторий **не входит** (он в `.gitignore`). Возьмите его у автора проекта (Ulagay) и положите в корень проекта рядом с `etl.py`. Без него шаг 5 ниже не сработает.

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

## Быстрый старт для команды (шаг за шагом)

Нужно заранее: **Python 3.10+**, **MySQL 8** (сервер запущен), **Git**, VS Code с расширениями Python и Jupyter. DBeaver или MySQL Workbench по желанию.

**1. Форк и клонирование**
1. На странице репозитория на GitHub нажмите **Fork**, затем скопируйте адрес *своего* форка.
2. В терминале:
```
git clone https://github.com/<ваш-ник>/cs205-text-to-sql.git
cd cs205-text-to-sql
```
3. Откройте папку в VS Code (File → Open Folder).

**2. Зависимости** (лучше в виртуальном окружении)
```
python -m venv .venv
.venv\Scripts\activate        # Windows (macOS/Linux: source .venv/bin/activate)
pip install -r requirements.txt
```
Установка займёт несколько минут. При первом запуске агента скачается модель эмбеддингов (~500 МБ), нужен интернет.

**3. Создать базу**
Выполните весь `schema.sql` как скрипт:
- DBeaver: откройте файл, нажмите **Alt+X** (Execute Script), а не Ctrl+Enter.
- или в терминале: `mysql -u root -p < schema.sql`

Скрипт **пересоздаёт** базу `cs205_realestate` с нуля. После него в базе 7 пустых таблиц, 3 VIEW и 2 процедуры.

**4. Пароль для пользователя агента** (агент работает под `agent_ro`, у него только SELECT и EXECUTE). Задайте свой пароль:
```sql
ALTER USER 'agent_ro'@'localhost' IDENTIFIED BY 'придумайте_пароль';
```

**5. Файл `.env`**
Скопируйте `.env.example` в `.env` (`copy .env.example .env`) и заполните:
- `MYSQL_PASSWORD` — пароль root от вашего MySQL;
- `AGENT_PASSWORD` — пароль из шага 4;
- `LLM_PROVIDER` и ключ к нему. Проще всего бесплатный **Groq**: ключ на console.groq.com, затем `LLM_PROVIDER=groq` и `GROQ_API_KEY=...`. Подходят и Gemini, OpenAI, Anthropic, xAI.

`.env` не коммитить и никому не отправлять: там пароли и ключи.

**6. Загрузить данные (ETL)**
Положите CSV рядом с `etl.py` и выполните:
```
python etl.py bishkek_apartments.csv
```
Скрипт чистит данные и заливает их в базу. В конце он печатает число строк по таблицам. Ожидается: locations 2763, residential_complexes 506, listings 8743, listing_descriptions 7597, listing_amenities 12047, listing_security 7993, listing_documents 8509.

**7. Запустить агента**
Откройте `agent.ipynb`, выберите справа вверху ядро Python из вашего `.venv` и нажмите **Run All**. Ячейки идут по порядку: подключение, индекс ChromaDB (создаётся в папке `chroma_db`, она в `.gitignore`), агент, демо на 4 бизнес-задачах.

**8. Веб-интерфейс** (по желанию)
```
streamlit run app.py
```
Откроется в браузере на `http://localhost:8501`.

**Если что-то не работает**
| Ошибка | Что делать |
|---|---|
| `Access denied for user` | неверный пароль в `.env`, сверьте `MYSQL_PASSWORD` и `AGENT_PASSWORD` |
| `Can't connect to MySQL server` | запустите сервер MySQL |
| `Unknown database cs205_realestate` | не выполнен шаг 3 |
| `ModuleNotFoundError` | не активировано `.venv` или не выполнен шаг 2; в ноутбуке выбрано не то ядро |
| `FileNotFoundError` на CSV | файл лежит не в корне проекта или другое имя |
| агент отвечает ошибкой 429 | лимит бесплатного LLM; подождите минуту или переключите `LLM_PROVIDER` |
| в таблицах пусто | не выполнен шаг 6 |

## Как работать в команде
- Каждый работает в **своём форке** и в отдельной ветке: `git checkout -b feature/<название>`.
- Изменения отправляйте в основной репозиторий через **Pull Request** (на GitHub: Contribute → Open pull request).
- Перед работой подтягивайте обновления: добавьте основной репозиторий как `upstream` и делайте `git pull upstream main`.
- Не коммитьте `.env`, `*.csv`, `chroma_db/`. Если случайно закоммитили ключ, сразу перевыпустите его.

## Что нужно уметь объяснить на защите
Схему и 3NF, ER-диаграмму (выше), зачем каждый индекс, как VIEW и процедуры отвечают на бизнес-задачи, как работает RAG (эмбеддинги, ChromaDB, top-k, примеры вопрос→SQL) и почему агент безопасен (проверка SQL, пользователь только для чтения).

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
