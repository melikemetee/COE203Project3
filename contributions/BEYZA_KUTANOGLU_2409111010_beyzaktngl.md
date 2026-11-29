- **Name:** Beyza Kutanoğlu
- **Student ID:** 2409111010
- **GitHub Username:** beyzaktngl
- 
In this project, I implemented the database access layer (`repository.py`) and wrote the main project documentation (`README.md`).

### 1. Database & Repository Layer (`repository.py`)
I designed and implemented `SqlFarmRepository` along with database connection helpers to handle all SQLite persistence and query logic cleanly away from the CLI and web layers:
- **Database Connection & Schema Setup:** Implemented `connect(path)` with `autocommit=True` and `PRAGMA foreign_keys = ON` to guarantee referential integrity across tables, and added `create_schema()` to initialize the database directly from `schema.sql`.
- **Data Mapping:** Wrote `planting_from_row(row)` to convert raw SQLite tuples into `Planting` domain objects and parse ISO date strings (`date.fromisoformat`).
- **CRUD Operations:** Implemented parameterized `INSERT`, `UPDATE`, and `DELETE` methods for core farm entities (`add_parcel`, `add_pesticide`, `add_planting`, `add_spraying`, `add_harvest`, `update_harvest_kg`, and `delete_harvest`) to prevent SQL injection and maintain clean data mutations.
- **Query & Yield Analytics Support:** Built reusable queries (`PLANTING_SELECT`, `get_planting`, `open_plantings`, `plantings_on_parcel`, `sprayings_for`, `parcel_by_name`, `list_parcels`, `pesticide_by_name`, `list_pesticides`) as well as historical yield queries (`previous_yield_on_parcel` and `crop_average_yield`) used by the business rules layer to detect `30%+` yield drops.

### 2. Project Documentation (`README.md`)
I authored `README.md` to clearly document the architecture and usage of the application for both users and evaluators:
- Explained the overall purpose of the system and mapped out every file in the repository (`farm.py`, `web.py`, `models.py`, `rules.py`, `repository.py`, `schema.sql`, and `contributions/`).
- Documented all CLI commands (`init`, `seed`, `add-parcel`, `add-pesticide`, `plant`, `spray`, `harvest`, `fix-harvest`, `undo-harvest`, `status`, `history`) with their arguments and behavior.
- Added setup and usage instructions for the local web interface (`web.py`), summarized the harvest waiting-interval and yield-drop rules, and provided an end-to-end Windows PowerShell demo workflow.
