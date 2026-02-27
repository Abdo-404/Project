import os

from cs50 import SQL
from flask import Flask, flash, redirect, render_template, request, session
from flask_session import Session
from werkzeug.security import check_password_hash, generate_password_hash

from helpers import apology, login_required, lookup, usd

# Configure application
app = Flask(__name__)

# Custom filter
app.jinja_env.filters["usd"] = usd

# Configure session to use filesystem (instead of signed cookies)
app.config["SESSION_PERMANENT"] = False
app.config["SESSION_TYPE"] = "filesystem"
Session(app)

# Configure CS50 Library to use SQLite database
db = SQL("sqlite:///finance.db")


@app.after_request
def after_request(response):
    """Ensure responses aren't cached"""
    response.headers["Cache-Control"] = "no-cache, no-store, must-revalidate"
    response.headers["Expires"] = 0
    response.headers["Pragma"] = "no-cache"
    return response


@app.route("/")
@login_required
def index():
    """Show portfolio of stocks"""
    try:
        stocks = db.execute("SELECT * FROM buy WHERE id = ?", session["user_id"])
        rows = db.execute("SELECT cash FROM users WHERE id = ?", session["user_id"])
        cash = rows[0]["cash"]
        total = 0
        for i in stocks:
            total += i["cash"] * i["number"]
        total += cash
        return render_template("index.html", stocks=stocks, cash=cash, total=total)
    except:
        session.clear()
        return redirect("/")


@app.route("/buy", methods=["GET", "POST"])
@login_required
def buy():
    """Buy shares of stock"""
    
    if request.method == "POST":

        symbol = request.form.get("symbol")

        if not symbol:
            return apology("must provide symbol")
        
        lookup_result = lookup(symbol)

        if not lookup_result:
            return apology(symbol + " not found")

        try:    
            number = int(request.form.get("shares"))
        except:
            return apology("at least pick one")

        if number < 1:
            return apology("at least pick one")

        name = lookup_result["name"]
        price = lookup_result["price"]
        total = price * number

        users_rows = db.execute("SELECT cash FROM users WHERE id = ?", session["user_id"])
        cash = users_rows[0]["cash"]

        if cash < total:
            return apology("you only have $" + str(cash))
        
        db.execute("UPDATE users SET cash = cash - ? WHERE id = ?", total, session["user_id"])

        buy_rows = db.execute("SELECT * FROM buy WHERE id = ? AND symbol = ?",
                              session["user_id"], name)

        if len(buy_rows) != 0:
            db.execute("UPDATE buy SET number = number + ? WHERE id = ? AND symbol = ?",
                       number, session["user_id"], name)
        else:
            db.execute("INSERT INTO buy (id, symbol, number, cash) VALUES(?, ?, ?, ?)",
                       session["user_id"], name, number, price)

        db.execute("INSERT INTO history (id, type, symbol, number, price) VALUES(?, ?, ?, ?, ?)",
                   session["user_id"], "buy", name, number, total)

        return redirect("/")

    else:
        return render_template("buy.html")


@app.route("/history")
@login_required
def history():
        
    history = db.execute("SELECT * FROM history WHERE id = ?", session["user_id"])
    return render_template("history.html", history=history)


@app.route("/login", methods=["GET", "POST"])
def login():
    """Log user in"""

    # Forget any user_id
    session.clear()

    # User reached route via POST (as by submitting a form via POST)
    if request.method == "POST":
        # Ensure username was submitted
        if not request.form.get("username"):
            return apology("must provide username", 403)

        # Ensure password was submitted
        elif not request.form.get("password"):
            return apology("must provide password", 403)

        # Query database for username
        rows = db.execute(
            "SELECT * FROM users WHERE username = ?", request.form.get("username")
        )

        # Ensure username exists and password is correct
        if len(rows) != 1 or not check_password_hash(
            rows[0]["hash"], request.form.get("password")
        ):
            return apology("invalid username and/or password", 403)

        # Remember which user has logged in
        session["user_id"] = rows[0]["id"]

        # Redirect user to home page
        return redirect("/")

    # User reached route via GET (as by clicking a link or via redirect)
    else:
        return render_template("login.html")


@app.route("/logout")
def logout():
    """Log user out"""

    # Forget any user_id
    session.clear()

    # Redirect user to login form
    return redirect("/")


@app.route("/quote", methods=["GET", "POST"])
@login_required
def quote():
    """Get stock quote."""
    if request.method == "POST":

        if not request.form.get("symbol"):
            return apology("must provide symbol")

        symbol = request.form.get("symbol")
        lookup_result = lookup(symbol)

        if not lookup_result:
            return apology(symbol + " not found")

        name = lookup_result["name"]
        price = lookup_result["price"]
        symbol = lookup_result["symbol"]

        return render_template("quoted.html", name=name, price=price, symbol=symbol)

    else:
        return render_template("quote.html")


@app.route("/register", methods=["GET", "POST"])
def register():
    """Register user"""

    session.clear()

    if request.method == "POST":

        if not request.form.get("username"):
            return apology("must provide username")

        elif not request.form.get("password"):
            return apology("must provide password")

        elif not request.form.get("password") == request.form.get("confirmation"):
            return apology("must verify password")
        
        new_user = request.form.get("username")
        new_pass = request.form.get("password")

        rows = db.execute("SELECT * FROM users WHERE username = ?", new_user)

        if len(rows) > 0:
            return apology("invalid username")

        db.execute("INSERT INTO users (username, hash) VALUES(?, ?)",
                   new_user, generate_password_hash(new_pass))
        return redirect("/")

    else:
        return render_template("register.html")


@app.route("/sell", methods=["GET", "POST"])
@login_required
def sell():
    """Sell shares of stock"""
    if request.method == "POST":
        
        symbol = request.form.get("symbol")

        if not symbol:
            return apology("must provide symbol")

        try:    
            number_input = int(request.form.get("shares"))
        except:
            return apology("at least pick one")

        if number_input < 1:
            return apology("at least pick one")

        stock = lookup(symbol)

        if stock:
            buy_rows = db.execute(
                "SELECT number FROM buy WHERE id = ? AND symbol = ?", session["user_id"], stock["name"])
            cost = stock["price"]
        else:
            buy_rows = db.execute(
                "SELECT number, cash FROM buy WHERE id = ? AND symbol = ?", session["user_id"], symbol)
            cost = buy_rows[0]["cash"]

        if len(buy_rows) != 1:
            return apology("you do not have " + symbol)

        number_have = buy_rows[0]["number"]

        if number_input > number_have:
            return apology("you only have " + str(number_have) + " " + symbol)

        price = cost * number_input

        db.execute("UPDATE users SET cash = cash + ? WHERE id = ?", price, session["user_id"])

        db.execute("UPDATE buy SET number = number - ? WHERE id = ? AND symbol = ?",
                   number_input, session["user_id"], symbol)

        db.execute("INSERT INTO history (id, type, symbol, number, price) VALUES(?, ?, ?, ?, ?)",
                   session["user_id"], "sell", symbol, number_input, price)

        return redirect("/")
    else:
        stocks = db.execute("SELECT * FROM buy WHERE id = ?", session["user_id"])
        return render_template("sell.html", stocks=stocks)
#   P r o j e c t  
 