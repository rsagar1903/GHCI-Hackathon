Backend Server

This is the backend server application for the project. It provides the API endpoints and manages database interactions.

🛠️ Tech Stack

Language: Python 3.x

Framework: Flask (Assumed based on app.py and instance folder)

Database: SQLite / SQL (Stored in database/ or instance/)

📂 Project Structure

backend_server/
├── database/         # Database files and migrations
├── instance/         # Instance-specific configuration (ignored by Git)
├── uploads/          # Directory for user-uploaded files
├── app.py            # Main application entry point
├── requirements.txt  # Python dependencies
└── .gitignore        # Git configuration


🚀 Getting Started

Follow these steps to set up the project locally.

Prerequisites

Python 3.8 or higher

pip (Python package installer)

Installation

Clone the repository

git clone <your-repo-url>
cd backend_server


Create a Virtual Environment (Recommended)

# Windows
python -m venv venv
venv\Scripts\activate

# macOS/Linux
python3 -m venv venv
source venv/bin/activate


Install Dependencies

pip install -r requirements.txt


Environment Setup

Ensure the instance and uploads folders exist (the app might create them automatically, but good to check).

If you have a .env file for secrets, create it in the root directory.

🏃‍♂️ Running the Server

To start the application in development mode:

python app.py


Or if using Flask commands:

flask run


The server will typically start at http://127.0.0.1:5000.

🛡️ Git Configuration

The following directories are sensitive or strictly local and are excluded from version control via .gitignore:

instance/ (Contains sensitive configs and local DBs)

database/ (If it contains the live local binary DB)

uploads/ (User-generated content)

__pycache__/ (Compiled Python files)

🤝 Contributing

Fork the repository

Create your feature branch (git checkout -b feature/AmazingFeature)

Commit your changes (git commit -m 'Add some AmazingFeature')

Push to the branch (git push origin feature/AmazingFeature)

Open a Pull Request