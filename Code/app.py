from flask import Flask, render_template, session, url_for, request, redirect, flash
from werkzeug.security import generate_password_hash, check_password_hash
import sqlite3
from datetime import datetime

app = Flask(__name__)
app.secret_key = "THEKEY"


def get_db():
    conn = sqlite3.connect("rolsa_database.db")
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    """
    This initialises the database creates tables like users table with
    attributes like user_id, username and password. Products table with attributes
    products_id, name, description and price. Booking table with 

    """
    try:
        conn = get_db()
        c = conn.cursor()
        
        # Create users table
        c.execute("""
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT UNIQUE NOT NULL,
                password TEXT NOT NULL
            )
        """)
        
        # Create products table 
        c.execute("""
            CREATE TABLE IF NOT EXISTS products (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                description TEXT,
                price REAL NOT NULL
            )
        """)
        
        # Create bookings table
        c.execute("""
            CREATE TABLE IF NOT EXISTS bookings (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                name TEXT NOT NULL,
                email TEXT NOT NULL,
                date TEXT NOT NULL,
                service TEXT NOT NULL,
                postcode TEXT NOT NULL,
                booking_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                status TEXT DEFAULT 'Confirmed',
                FOREIGN KEY (user_id) REFERENCES users(id)
            )
        """)
        
        # Create purchase table
        c.execute("""
            CREATE TABLE IF NOT EXISTS purchases (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                product_id INTEGER NOT NULL,
                quantity INTEGER NOT NULL,
                address TEXT NOT NULL,
                purchase_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                total_price REAL NOT NULL,
                status TEXT DEFAULT 'Order Confirmed',
                FOREIGN KEY (user_id) REFERENCES users(id),
                FOREIGN KEY (product_id) REFERENCES products(id)
            )
        """)
        
        # Insert sample product (only if table is empty)
        c.execute("SELECT COUNT(*) FROM products")
        if c.fetchone()[0] == 0:
            c.executemany(
                "INSERT INTO products (name, description, price) VALUES (?, ?, ?)",
                [
                    ("Solar Panel", "Roof-mounted solar panels", 299.99),
                    ("EV Charger", "Home electric vehicle charger", 499.99),
                    ("Smart energy system", "Smart home energy management systems", 99.99)
                ]
            )
        
        conn.commit()
    except sqlite3.Error as e:
        print(f"Database error: {e}")
    finally:
        conn.close()

@app.route("/")
def index():
    return render_template("index.html")

@app.route("/products")
def products():
    """
    This route to get to products page selects all elements from product
    database and then returns that to the template which is my product.html.

    """
    conn = get_db()
    products = conn.execute("SELECT * FROM products").fetchall()
    conn.close()
    return render_template("products.html", products=products)

@app.route("/services", methods=["GET", "POST"])
def services():
    """
    This route for services retrieves and sends data. First the sends data e.g.
    the users id and if its not active/ur not logged in then it would warn the user
    and redirect them. 

    """
    if request.method == "POST":
        if "user_id" not in session:
            flash("Please login to book a service.", "warning")
            return redirect(url_for("login"))
        
        name = request.form["name"]
        email = request.form["email"]
        date = request.form["date"]
        service = request.form["service"]
        postcode = request.form["postcode"]

        """
        This part of the service code makes sure that you cannot book in the past
        or too far into the future.

        """
        
        try:
            booking_date = datetime.strptime(date, "%Y-%m-%d")
            if booking_date.date() < datetime.now().date():
                flash("Error: Booking date cannot be in the past. Please select a future date.", "danger")
                return redirect(url_for("services"))
        except ValueError:
            flash("Error: Invalid date format.", "danger")
            return redirect(url_for("services"))
        
    #Validation checks for email format 
        if not email or "@" not in email:
            flash("Error: Please enter a valid email address.", "danger")
            return redirect(url_for("services"))
    #Validation checks for valid name 
        if not name or len(name.strip()) < 2:
            flash("Error: Please enter a valid name.", "danger")
            return redirect(url_for("services"))
    #Validation checks for somewhat valid postcode
        if not postcode or len(postcode.strip()) < 1:
            flash("Error: Please enter a postcode.", "danger")
            return redirect(url_for("services"))
        
        """
        After user inputs data, the data is then sent to the database each value like, user_id,
        name, email, date, service, postcode is sent to the db.

        """

        conn = get_db()
        c = conn.cursor()
        c.execute("""
            INSERT INTO bookings (user_id, name, email, date, service, postcode)
            VALUES (?, ?, ?, ?, ?, ?)
        """, (session["user_id"], name, email, date, service, postcode))
        conn.commit()
        conn.close()
        
        flash("Service booking confirmed! Check your account dashboard.", "success")
        return redirect(url_for("account"))
    
    today = datetime.now().strftime("%Y-%m-%d")
    return render_template("services.html", today_date=today)

@app.route("/energytools", methods=["GET", "POST"])
def energytools():
    monthly_cost = None
    yearly_cost = None
    error = None

    if request.method == "POST":
        try:
            daily_kwh = float(request.form["daily_kwh"])
            cost_per_kwh = float(request.form["cost_per_kwh"])

            if daily_kwh <= 0:
                error = "Daily energy usage must be greater than 0 kWh."
            elif cost_per_kwh <= 0:
                error = "Cost per kWh must be greater than 0."
            elif daily_kwh > 500:
                error = "Daily energy usage is unreasonably high. Please enter a value up to 500 kWh."
            elif cost_per_kwh > 100:
                error = "Cost per kWh is unreasonably high. Please enter a value up to £100."
            else:
                monthly_cost = round(daily_kwh * cost_per_kwh * 30, 2)
                yearly_cost = round(daily_kwh * cost_per_kwh * 365, 2)
        except ValueError:
            error = "Please enter valid numbers for both fields."

    return render_template(
        "energy_tools.html",
        monthly_cost=monthly_cost,
        yearly_cost=yearly_cost,
        error=error
    )

@app.route("/account")
def account():
   if "user_id" not in session:
       return redirect(url_for("login"))
   
   username = session.get("username")
   user_id = session.get("user_id")
   
   conn = get_db()

   bookings = conn.execute("""
       SELECT * FROM bookings WHERE user_id = ? ORDER BY booking_date DESC
   """, (user_id,)).fetchall()

   purchases = conn.execute("""
       SELECT p.*, pr.name, pr.price FROM purchases p
       JOIN products pr ON p.product_id = pr.id
       WHERE p.user_id = ? ORDER BY p.purchase_date DESC
   """, (user_id,)).fetchall()
   
   conn.close()
   
   return render_template("account.html", username=username, bookings=bookings, purchases=purchases)

@app.route("/resources")
def resources():
    return render_template("resources.html", resources=resources)

@app.route("/purchase", methods=["GET", "POST"])
def purchase():
    conn = get_db()
    products = conn.execute("SELECT * FROM products").fetchall()
    
    if request.method == "POST":
        if "user_id" not in session:
            flash("Please login to make a purchase.", "warning")
            conn.close()
            return redirect(url_for("login"))
        
        try:
            product_id = int(request.form["product"])
            quantity = int(request.form["quantity"])
            address = request.form["address"]

            if quantity <= 0:
                flash("Error: Quantity must be at least 1.", "danger")
                conn.close()
                return redirect(url_for("purchase"))
            elif quantity > 1000:
                flash("Error: Quantity cannot exceed 1000 items per order.", "danger")
                conn.close()
                return redirect(url_for("purchase"))

            if not address or len(address.strip()) < 1:
                flash("Error: Please enter a shipping address.", "danger")
                conn.close()
                return redirect(url_for("purchase"))

            product = conn.execute(
                "SELECT * FROM products WHERE id = ?", 
                (product_id,)
            ).fetchone()
            
            if product:
                total_price = product["price"] * quantity
                
                c = conn.cursor()
                c.execute("""
                    INSERT INTO purchases (user_id, product_id, quantity, address, total_price)
                    VALUES (?, ?, ?, ?, ?)
                """, (session["user_id"], product_id, quantity, address, total_price))
                conn.commit()
                
                flash(f"Order confirmed! Total: £{total_price:.2f}", "success")
                conn.close()
                return redirect(url_for("account"))
            else:
                flash("Error: Product not found.", "danger")
        except (ValueError, TypeError):
            flash("Error: Invalid input. Please check your details.", "danger")
    
    conn.close()
    return render_template("purchase.html", products=products)

@app.route("/register", methods=["GET", "POST"])
def register():
   if request.method == "POST":
       username = request.form["username"]
       password = request.form["password"]

       if len(username) <3 or len(username) > 20:
           flash("Username must be between 3 and 20 characters.", "danger")
           return redirect(url_for("register"))
       if len(password) <8:
           flash("Password must be at least 8 characters long", "danger")
           return redirect(url_for("register"))    
       hashed_pw = generate_password_hash(password)

       conn = get_db()
       c = conn.cursor()
       try:
           c.execute(
               "INSERT INTO users (username, password) VALUES (?, ?)",
               (username, hashed_pw)
           )
           conn.commit()
       except:
           conn.close()
           return "Username already exists"
       conn.close()
       return redirect("/login")
   return render_template("register.html")



@app.route("/login", methods=["GET", "POST"])
def login():
   if request.method == "POST":
       username = request.form["username"]
       password = request.form["password"]
       conn = get_db()
       user = conn.execute(
           "SELECT * FROM users WHERE username = ?",
           (username,)
       ).fetchone()
       conn.close()
       if user and check_password_hash(user["password"], password):
           session["user_id"] = user["id"]
           session["username"] = user["username"]
           return redirect(url_for("index"))
       else:
           flash("Invalid username or password. Please try again.", "danger")
           return redirect(url_for("login"))
   return render_template("login.html")

@app.route("/logout")
def logout():
    if "user_id" in session:
        session.clear()
    return redirect(url_for("index"))

if __name__ == "__main__":
    init_db()
    app.run( host=('0.0.0.0'), port= 5000, debug=True)