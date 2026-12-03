import mysql.connector

DB_CONFIG = {
    "host": "localhost",
    "user": "root",
    "password": ""
}

DATABASE_NAME = "task_management_db"


def get_db_connection():
    return mysql.connector.connect(
        host="localhost",
        user="root",
        password="",
        database=DATABASE_NAME
    )


def initialize_database():
    connection = mysql.connector.connect(**DB_CONFIG)
    cursor = connection.cursor()

    cursor.execute(
        f"CREATE DATABASE IF NOT EXISTS {DATABASE_NAME}"
    )
    cursor.execute(f"USE {DATABASE_NAME}")

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS users (
            user_id INT AUTO_INCREMENT PRIMARY KEY,
            full_name VARCHAR(100) NOT NULL,
            email VARCHAR(100) UNIQUE NOT NULL,
            password VARCHAR(255) NOT NULL
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS categories (
            category_id INT AUTO_INCREMENT PRIMARY KEY,
            user_id INT NOT NULL,
            category_name VARCHAR(100) NOT NULL,
            description TEXT,
            FOREIGN KEY (user_id) REFERENCES users(user_id)
            ON DELETE CASCADE
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS tasks (
            task_id INT AUTO_INCREMENT PRIMARY KEY,
            user_id INT NOT NULL,
            category_id INT NULL,
            task_title VARCHAR(150) NOT NULL,
            description TEXT,
            due_date DATE,
            status VARCHAR(30) DEFAULT 'Pending',
            FOREIGN KEY (user_id) REFERENCES users(user_id)
            ON DELETE CASCADE,
            FOREIGN KEY (category_id) REFERENCES categories(category_id)
            ON DELETE SET NULL
        )
    """)

    connection.commit()
    cursor.close()
    connection.close()
    print("Database and tables are ready!")


if __name__ == "__main__":
    initialize_database()
