"""Apply a forward-only migration; production policy is supplied by operators."""

def migrate(connection):
    connection.execute("ALTER TABLE accounts ADD COLUMN display_name TEXT")
