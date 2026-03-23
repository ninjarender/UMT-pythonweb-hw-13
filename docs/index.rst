Contacts REST API
=================

A REST API for managing contacts built with FastAPI and SQLAlchemy.

Features
--------

* User registration and JWT-based authentication
* Email verification
* Password reset via email
* Role-based access control (``user`` / ``admin``)
* Redis caching for authenticated user lookups
* Full contacts CRUD with search and birthday reminder
* Rate limiting via SlowAPI
* Avatar upload via Cloudinary (admin only)

.. toctree::
   :maxdepth: 2
   :caption: Modules:

   modules/database
   modules/models
   modules/schemas
   modules/main
   modules/routes_auth
   modules/routes_contacts
   modules/routes_users
   modules/services_auth
   modules/services_email

Indices and tables
==================

* :ref:`genindex`
* :ref:`modindex`
* :ref:`search`
