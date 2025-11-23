from flask import redirect, url_for, request, Response
from flask_admin import Admin, AdminIndexView
from flask_admin.contrib.sqla import ModelView
from models import User, Message, db


def _auth_required_response():
	return Response('Authentication required', 401, {'WWW-Authenticate': 'Basic realm="Admin Area"'})


def _check_basic_auth():
	auth = request.authorization
	if not auth:
		return False
	user = User.query.filter_by(username=auth.username).first()
	if user and user.check_password(auth.password):
		return True
	return False


class SecureModelView(ModelView):
	# Require HTTP Basic Auth for admin access. This prompts the browser
	# for username/password even if a Flask-Login session exists.
	def is_accessible(self):
		return _check_basic_auth()

	def inaccessible_callback(self, name, **kwargs):
		# Return a 401 with WWW-Authenticate to trigger browser credential prompt
		return _auth_required_response()


class SecureAdminIndexView(AdminIndexView):
	def is_accessible(self):
		return _check_basic_auth()

	def inaccessible_callback(self, name, **kwargs):
		return _auth_required_response()


def init_admin(app):
	"""Initialize Flask-Admin with views that require HTTP Basic Auth.

	Call `init_admin(app)` from your application module after app creation.
	Visiting `/admin` will prompt for username/password via the browser dialog.
	"""
	admin = Admin(app, name='Chat Admin', index_view=SecureAdminIndexView())
	admin.add_view(SecureModelView(User, db.session))
	admin.add_view(SecureModelView(Message, db.session))
	return admin
