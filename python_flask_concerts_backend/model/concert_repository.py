from datetime import datetime

from . import database


def get_concerts(database_path=None, upcoming_only=False):
    connection = database.connect_database(database_path)
    try:
        concerts = connection.execute(
            """
            SELECT id, title, artist, genre, venue, event_date, description, price
            FROM concerts
            ORDER BY event_date, title
            """
        ).fetchall()
        if not upcoming_only:
            return concerts
        return [
            concert
            for concert in concerts
            if is_upcoming(datetime.fromisoformat(concert["event_date"]))
        ]
    finally:
        connection.close()


def get_concert(concert_id, database_path=None):
    connection = database.connect_database(database_path)
    try:
        return connection.execute(
            """
            SELECT id, title, artist, genre, venue, event_date, description, price
            FROM concerts WHERE id = ?
            """,
            (concert_id,),
        ).fetchone()
    finally:
        connection.close()


def save_concert(concert, concert_id=None, database_path=None):
    connection = database.connect_database(database_path)
    try:
        if concert_id is None:
            cursor = connection.execute(
                """
                INSERT INTO concerts
                    (title, artist, genre, venue, event_date, description, price)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                _concert_values(concert),
            )
            saved_id = cursor.lastrowid
        else:
            cursor = connection.execute(
                """
                UPDATE concerts SET
                    title = ?, artist = ?, genre = ?, venue = ?, event_date = ?,
                    description = ?, price = ?
                WHERE id = ?
                """,
                (*_concert_values(concert), concert_id),
            )
            if cursor.rowcount == 0:
                connection.rollback()
                return None
            saved_id = concert_id
        connection.commit()
        return saved_id
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def delete_concert(concert_id, database_path=None):
    connection = database.connect_database(database_path)
    try:
        cursor = connection.execute("DELETE FROM concerts WHERE id = ?", (concert_id,))
        connection.commit()
        return cursor.rowcount > 0
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def get_concert_feed(search, client_id, page, page_size, database_path=None):
    connection = database.connect_database(database_path)
    try:
        search_pattern = f"%{search.strip()}%"
        where = """
            WHERE datetime(c.event_date) > datetime('now')
              AND (? = '' OR c.title LIKE ? COLLATE NOCASE
                   OR c.artist LIKE ? COLLATE NOCASE
                   OR c.genre LIKE ? COLLATE NOCASE
                   OR c.venue LIKE ? COLLATE NOCASE)
        """
        parameters = (search.strip(), search_pattern, search_pattern, search_pattern, search_pattern)
        total = connection.execute(
            f"SELECT COUNT(*) FROM concerts c {where}", parameters
        ).fetchone()[0]
        rows = connection.execute(
            f"""
            SELECT c.id, c.title, c.artist, c.genre, c.venue, c.event_date,
                   c.description, c.price, COUNT(DISTINCT l.client_id) AS like_count,
                   COALESCE(MAX(l.client_id = ?), 0) AS liked
            FROM concerts c
            LEFT JOIN concert_likes l ON l.concert_id = c.id
            {where}
            GROUP BY c.id
            ORDER BY c.event_date, c.title
            LIMIT ? OFFSET ?
            """,
            (client_id, *parameters, page_size, (page - 1) * page_size),
        ).fetchall()
        return rows, total
    finally:
        connection.close()


def get_concert_comments(concert_id, database_path=None):
    connection = database.connect_database(database_path)
    try:
        return connection.execute(
            """
            SELECT id, concert_id, display_name, content, created_at
            FROM concert_comments
            WHERE concert_id = ?
            ORDER BY created_at DESC, id DESC
            """,
            (concert_id,),
        ).fetchall()
    finally:
        connection.close()


def save_concert_comment(concert_id, display_name, content, database_path=None):
    connection = database.connect_database(database_path)
    try:
        cursor = connection.execute(
            """
            INSERT INTO concert_comments (concert_id, display_name, content)
            VALUES (?, ?, ?)
            """,
            (concert_id, display_name, content),
        )
        connection.commit()
        return connection.execute(
            """
            SELECT id, concert_id, display_name, content, created_at
            FROM concert_comments WHERE id = ?
            """,
            (cursor.lastrowid,),
        ).fetchone()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def set_concert_like(concert_id, client_id, liked, database_path=None):
    connection = database.connect_database(database_path)
    try:
        if liked:
            connection.execute(
                """
                INSERT OR IGNORE INTO concert_likes (concert_id, client_id)
                VALUES (?, ?)
                """,
                (concert_id, client_id),
            )
        else:
            connection.execute(
                "DELETE FROM concert_likes WHERE concert_id = ? AND client_id = ?",
                (concert_id, client_id),
            )
        connection.commit()
        return connection.execute(
            "SELECT COUNT(*) FROM concert_likes WHERE concert_id = ?",
            (concert_id,),
        ).fetchone()[0]
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def get_reservations(database_path=None, concert_id=None):
    connection = database.connect_database(database_path)
    try:
        query = """
            SELECT r.id, r.concert_id, c.title AS concert_title,
                   r.first_name, r.last_name, r.email, r.phone, r.ticket_type,
                   r.quantity, r.special_requests, r.created_at, r.payment_status
            FROM reservations r
            JOIN concerts c ON c.id = r.concert_id
        """
        parameters = ()
        if concert_id is not None:
            query += " WHERE r.concert_id = ?"
            parameters = (concert_id,)
        query += " ORDER BY r.created_at DESC, r.id DESC"
        return connection.execute(query, parameters).fetchall()
    finally:
        connection.close()

def save_reservation(
    reservation, reservation_id=None, database_path=None, payment_status="manual"
):
    connection = database.connect_database(database_path)
    try:
        values = _reservation_values(reservation)
        if reservation_id is None:
            cursor = connection.execute(
                """
                INSERT INTO reservations
                    (concert_id, first_name, last_name, email, phone, ticket_type,
                     quantity, special_requests, payment_status)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (*values, payment_status),
            )
            saved_id = cursor.lastrowid
        else:
            cursor = connection.execute(
                """
                UPDATE reservations SET
                    concert_id = ?, first_name = ?, last_name = ?, email = ?,
                    phone = ?, ticket_type = ?, quantity = ?, special_requests = ?
                WHERE id = ?
                """,
                (*values, reservation_id),
            )
            if cursor.rowcount == 0:
                connection.rollback()
                return None
            saved_id = reservation_id
        connection.commit()
        return saved_id
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def set_reservation_stripe_session(reservation_id, session_id, database_path=None):
    connection = database.connect_database(database_path)
    try:
        connection.execute(
            "UPDATE reservations SET stripe_session_id = ? WHERE id = ?",
            (session_id, reservation_id),
        )
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def get_reservation_by_stripe_session(session_id, database_path=None):
    connection = database.connect_database(database_path)
    try:
        return connection.execute(
            """
            SELECT r.id, r.concert_id, c.title AS concert_title,
                   r.first_name, r.last_name, r.email, r.phone, r.ticket_type,
                   r.quantity, r.special_requests, r.created_at, r.payment_status
            FROM reservations r
            JOIN concerts c ON c.id = r.concert_id
            WHERE r.stripe_session_id = ?
            """,
            (session_id,),
        ).fetchone()
    finally:
        connection.close()


def set_payment_status_by_session(
    session_id, status, database_path=None, reservation_id=None
):
    connection = database.connect_database(database_path)
    try:
        query = """
            UPDATE reservations
            SET payment_status = ?
            WHERE payment_status = 'pending' AND stripe_session_id = ?
        """
        parameters = (status, session_id)
        if reservation_id is not None:
            query = """
                UPDATE reservations
                SET payment_status = ?
                WHERE payment_status = 'pending'
                  AND (stripe_session_id = ? OR id = ?)
            """
            parameters = (status, session_id, reservation_id)
        connection.execute(query, parameters)
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def delete_reservation(reservation_id, database_path=None):
    connection = database.connect_database(database_path)
    try:
        cursor = connection.execute(
            "DELETE FROM reservations WHERE id = ?", (reservation_id,)
        )
        connection.commit()
        return cursor.rowcount > 0
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def _concert_values(concert):
    return (
        concert["title"],
        concert["artist"],
        concert["genre"],
        concert["venue"],
        concert["event_date"],
        concert["description"],
        concert["price"],
    )


def _reservation_values(reservation):
    return (
        reservation["concert_id"],
        reservation["first_name"],
        reservation["last_name"],
        reservation["email"],
        reservation["phone"],
        reservation["ticket_type"],
        reservation["quantity"],
        reservation["special_requests"],
    )


def is_upcoming(event_date):
    now = datetime.now(event_date.tzinfo) if event_date.tzinfo else datetime.now()
    return event_date > now
