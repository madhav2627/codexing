from app.routes.admin_api import admin_api
from app.routes.aptitude_admin_api import aptitude_admin_api
from app.routes.aptitude_api import aptitude_api
from app.routes.auth_api import auth_api
from app.routes.community_api import community_api
from app.routes.compiler_api import compiler_api
from app.routes.contests_api import contests_api
from app.routes.learn_api import learn_api
from app.routes.pages import pages
from app.routes.problems_api import problems_api
from app.routes.student_api import student_api

ALL_BLUEPRINTS = [
    pages,
    auth_api,
    student_api,
    problems_api,
    compiler_api,
    learn_api,
    aptitude_api,
    aptitude_admin_api,
    contests_api,
    community_api,
    admin_api,
]
