from flask_wtf import FlaskForm
from wtforms import StringField, TextAreaField
from wtforms.validators import DataRequired, Email, Length, Optional


class ContactForm(FlaskForm):
    name = StringField("Name", validators=[DataRequired(), Length(max=100)])
    email = StringField("Email", validators=[DataRequired(), Email(), Length(max=254)])
    company = StringField("Company", validators=[Optional(), Length(max=100)])
    message = TextAreaField("How can we help?", validators=[DataRequired(), Length(min=10, max=4000)])
    # Honeypot: hidden from humans; bots fill it in.
    website = StringField("Website", validators=[Optional()])
