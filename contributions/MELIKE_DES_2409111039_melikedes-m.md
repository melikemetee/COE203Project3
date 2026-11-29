*Name:* Melike DEŞ  
*Student ID:* 2409111039  
*GitHub Username:* melikedes-m

## Contributions

In this project, I implemented the command-line layer (main.py) that connects the repository and business rules.

*CLI Layer (main.py)*

* *Input Validation:* Wrote the iso_date, positive_num and non_neg_int argparse types and clean() to reject invalid input before it reaches the database.
* *Error Handling:* Added a custom FarmError and turned sqlite3.IntegrityError into clear messages.
* *Commands:* Implemented init, seed, add_parcel, add_pesticide and plant, including a check that blocks planting on a parcel with an unharvested crop.
* *Yield Reporting:* Built show_yield to compare yield per decare with a reference and raise an alert with next steps on a drop.
* *Demo Data:* Added seed_demo_data to fill an empty database with sample data.

