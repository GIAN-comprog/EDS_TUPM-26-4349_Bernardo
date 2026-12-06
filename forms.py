from flask_wtf import FlaskForm
from wtforms import StringField, PasswordField, SubmitField
from wtforms.validators import InputRequired, Email, Length, EqualTo, ValidationError
from models import User


class RegisterForm(FlaskForm):
    email = StringField("Email", validators=[
        InputRequired(message="Email is required."),
        Email(message="Enter a valid email address."),
        Length(max=150)])
    password = PasswordField("Password", validators=[
        InputRequired(message="Password is required."),
        Length(min=8, message="Use at least 8 characters.")])
    confirm = PasswordField("Confirm password", validators=[
        InputRequired(message="Please confirm your password."),
        EqualTo("password", message="Passwords do not match.")])
    submit = SubmitField("Create account")

    def validate_email(self, field):
        if User.query.filter_by(email=field.data.strip().lower()).first():
            raise ValidationError("That email is already registered.")


class LoginForm(FlaskForm):
    email = StringField("Email", validators=[
        InputRequired(message="Email is required."), Email(message="Enter a valid email address.")])
    password = PasswordField("Password", validators=[InputRequired(message="Password is required.")])
    submit = SubmitField("Sign in")
