#!/usr/bin/python3
"""
Flask Application
"""
from app.models import storage
from app.api.v1.views import app_views
from os import environ
from flask import Flask, render_template, make_response, jsonify
from flask_cors import CORS

app = Flask(__name__)
app.config['JSONIFY_PRETTYPRINT_REGULAR'] = True
app.register_blueprint(app_views)
cors = CORS(app, resources={r"/*": {"origins": "*"}})


@app.teardown_appcontext
def close_db(error):
    """ Close Storage """
    storage.close()


@app.errorhandler(404)
def not_found(error):
    """ 404 Error
    ---
    responses:
      404:
        description: a resource was not found
    """
    return make_response(jsonify({'error': "Not found"}), 404)


def build_error_payload(default_message, error):
    """
    Normalize Flask and unexpected exceptions into a JSON payload.
    """
    description = getattr(error, 'description', None)
    if description:
        return {'message': description, 'description': description}
    message = str(error) if str(error) else default_message
    return {'message': message, 'description': message}


@app.errorhandler(400)
def bad_request(error):
    """
    Return JSON for bad request errors.
    """
    return make_response(jsonify(build_error_payload('Bad request', error)), 400)


@app.errorhandler(401)
def unauthorized(error):
    """
    Return JSON for unauthorized errors.
    """
    return make_response(jsonify(build_error_payload('Unauthorized', error)), 401)


@app.errorhandler(403)
def forbidden(error):
    """
    Return JSON for forbidden errors.
    """
    return make_response(jsonify(build_error_payload('Forbidden', error)), 403)


@app.errorhandler(500)
def internal_server_error(error):
    """
    Return JSON for unhandled server errors.
    """
    return make_response(
        jsonify(build_error_payload('Internal server error', error)),
        500,
    )


if __name__ == "__main__":
    """ Main Function """
    # Accept both legacy typo keys (BVC_*) and documented keys (BCV_*).
    host = environ.get('BCV_API_HOST') or environ.get('BVC_API_HOST')
    port = environ.get('BCV_API_PORT') or environ.get('BVC_API_PORT')
    debug = environ.get("BCV_DEV")
    if not host:
        host = '0.0.0.0'
    if not port:
        port = '5000'
    if debug:
        debug = True
    else:
        debug = False
    app.run(host=host, port=port, debug=debug, threaded=True)
