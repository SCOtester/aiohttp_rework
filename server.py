import json
import os
from datetime import datetime, timedelta

import bcrypt
import jwt
from aiohttp import web
from dotenv import load_dotenv
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from db import Advertisement, Session, User, close_orm, init_orm

load_dotenv()

JWT_SECRET = os.getenv("JWT_SECRET")
JWT_ALGORITHM = os.getenv("JWT_ALGORITHM", "HS256")
TOKEN_EXPIRE_MINUTES = int(os.getenv("TOKEN_EXPIRE_MINUTES", "120"))

if not JWT_SECRET:
    raise RuntimeError("JWT_SECRET is not set in .env")


def hash_password(password: str):
    password = password.encode()
    password = bcrypt.hashpw(password, bcrypt.gensalt())
    password = password.decode()
    return password


def check_password(password: str, password_hash: str):
    password = password.encode()
    password_hash = password_hash.encode()
    return bcrypt.checkpw(password, password_hash)


def create_token(user: User):
    payload = {
        "user_id": user.id,
        "exp": datetime.utcnow() + timedelta(minutes=TOKEN_EXPIRE_MINUTES),
    }
    token = jwt.encode(payload, JWT_SECRET, algorithm=JWT_ALGORITHM)
    return token


app = web.Application()


async def orm_context(app: web.Application):
    print("START")
    await init_orm()
    yield
    await close_orm()
    print("STOP")


@web.middleware
async def session_middleware(request: web.Request, handler):
    async with Session() as session:
        request["session"] = session
        response = await handler(request)
        return response


app.cleanup_ctx.append(orm_context)
app.middlewares.append(session_middleware)


def get_http_error(error_cls, message: str | dict | list):
    err_msg = {"error": message}
    err_msg = json.dumps(err_msg, ensure_ascii=False)
    err = error_cls(text=err_msg, content_type="application/json")
    return err


async def get_json(request: web.Request):
    try:
        json_data = await request.json()
    except Exception:
        raise get_http_error(web.HTTPBadRequest, "invalid json")

    if not isinstance(json_data, dict):
        raise get_http_error(web.HTTPBadRequest, "json must be object")

    return json_data


def validate_string_field(json_data: dict, field_name: str):
    value = json_data.get(field_name)
    if not isinstance(value, str) or not value.strip():
        raise get_http_error(
            web.HTTPBadRequest,
            f"{field_name} must be non-empty string",
        )


def validate_register_data(json_data: dict):
    required_fields = ("username", "email", "password")

    for field in required_fields:
        if field not in json_data:
            raise get_http_error(web.HTTPBadRequest, f"{field} is required")

    validate_string_field(json_data, "username")
    validate_string_field(json_data, "email")
    validate_string_field(json_data, "password")

    if "@" not in json_data["email"]:
        raise get_http_error(web.HTTPBadRequest, "email is invalid")


def validate_login_data(json_data: dict):
    required_fields = ("email", "password")

    for field in required_fields:
        if field not in json_data:
            raise get_http_error(web.HTTPBadRequest, f"{field} is required")

    validate_string_field(json_data, "email")
    validate_string_field(json_data, "password")


def validate_create_advertisement_data(json_data: dict):
    required_fields = ("title", "description")

    for field in required_fields:
        if field not in json_data:
            raise get_http_error(web.HTTPBadRequest, f"{field} is required")

    validate_string_field(json_data, "title")
    validate_string_field(json_data, "description")


def validate_patch_advertisement_data(json_data: dict):
    if not json_data:
        raise get_http_error(web.HTTPBadRequest, "empty request body")

    allowed_fields = {"title", "description"}

    for field, value in json_data.items():
        if field not in allowed_fields:
            raise get_http_error(web.HTTPBadRequest, f"{field} cannot be updated")

        if not isinstance(value, str) or not value.strip():
            raise get_http_error(
                web.HTTPBadRequest,
                f"{field} must be non-empty string",
            )


async def add_user(user: User, session: AsyncSession):
    session.add(user)
    try:
        await session.commit()
        await session.refresh(user)
    except IntegrityError:
        await session.rollback()
        raise get_http_error(web.HTTPConflict, message="User already exists")


async def add_advertisement(advertisement: Advertisement, session: AsyncSession):
    session.add(advertisement)
    try:
        await session.commit()
        await session.refresh(advertisement)
    except IntegrityError:
        await session.rollback()
        raise get_http_error(web.HTTPConflict, message="Database conflict")


def get_bearer_token(request: web.Request):
    auth_header = request.headers.get("Authorization")
    if not auth_header:
        raise get_http_error(
            web.HTTPUnauthorized,
            "Authorization header is required",
        )

    scheme, _, token = auth_header.partition(" ")
    if scheme != "Bearer" or not token:
        raise get_http_error(
            web.HTTPUnauthorized,
            "Invalid Authorization header",
        )

    return token


async def get_auth_user(request: web.Request):
    token = get_bearer_token(request)

    try:
        payload = jwt.decode(token, JWT_SECRET, algorithms=[JWT_ALGORITHM])
    except jwt.ExpiredSignatureError:
        raise get_http_error(web.HTTPUnauthorized, "Token expired")
    except jwt.InvalidTokenError:
        raise get_http_error(web.HTTPUnauthorized, "Invalid token")

    user_id = payload.get("user_id")
    if not isinstance(user_id, int):
        raise get_http_error(web.HTTPUnauthorized, "Invalid token payload")

    session: AsyncSession = request["session"]
    user = await session.get(User, user_id)
    if user is None:
        raise get_http_error(web.HTTPUnauthorized, "User not found")

    return user


async def get_advertisement_by_id(
    advertisement_id: int,
    session: AsyncSession,
):
    stmt = (
        select(Advertisement)
        .where(Advertisement.id == advertisement_id)
        .options(selectinload(Advertisement.owner))
    )
    advertisement = await session.scalar(stmt)
    return advertisement


class UserView(web.View):

    @property
    def session(self) -> AsyncSession:
        return self.request["session"]

    async def post(self):
        json_data = await get_json(self.request)
        validate_register_data(json_data)

        user = User(
            username=json_data["username"],
            email=json_data["email"],
            password_hash=hash_password(json_data["password"]),
        )

        await add_user(user, self.session)
        return web.json_response(user.dict, status=201)


class LoginView(web.View):

    @property
    def session(self) -> AsyncSession:
        return self.request["session"]

    async def post(self):
        json_data = await get_json(self.request)
        validate_login_data(json_data)

        stmt = select(User).where(User.email == json_data["email"])
        user = await self.session.scalar(stmt)

        if user is None or not check_password(
            json_data["password"],
            user.password_hash,
        ):
            raise get_http_error(web.HTTPUnauthorized, "Invalid email or password")

        token = create_token(user)

        return web.json_response(
            {
                "token": token,
                "user": user.dict,
            }
        )


class AdvertisementListView(web.View):

    @property
    def session(self) -> AsyncSession:
        return self.request["session"]

    async def get(self):
        stmt = (
            select(Advertisement)
            .options(selectinload(Advertisement.owner))
            .order_by(Advertisement.id.desc())
        )
        advertisements = await self.session.scalars(stmt)
        return web.json_response([ad.dict for ad in advertisements.all()])

    async def post(self):
        user = await get_auth_user(self.request)

        json_data = await get_json(self.request)
        validate_create_advertisement_data(json_data)

        advertisement = Advertisement(
            title=json_data["title"],
            description=json_data["description"],
            owner_id=user.id,
        )

        await add_advertisement(advertisement, self.session)

        advertisement = await get_advertisement_by_id(advertisement.id, self.session)
        return web.json_response(advertisement.dict, status=201)


class AdvertisementView(web.View):

    @property
    def session(self) -> AsyncSession:
        return self.request["session"]

    @property
    def advertisement_id(self) -> int:
        return int(self.request.match_info["advertisement_id"])

    async def get_advertisement(self):
        advertisement = await get_advertisement_by_id(
            self.advertisement_id,
            self.session,
        )
        if advertisement is None:
            raise get_http_error(web.HTTPNotFound, "Advertisement not found")
        return advertisement

    async def check_owner(self, advertisement: Advertisement):
        user = await get_auth_user(self.request)
        if advertisement.owner_id != user.id:
            raise get_http_error(
                web.HTTPForbidden,
                "You can edit or delete only your own advertisement",
            )
        return user

    async def get(self):
        advertisement = await self.get_advertisement()
        return web.json_response(advertisement.dict)

    async def patch(self):
        json_data = await get_json(self.request)
        validate_patch_advertisement_data(json_data)

        advertisement = await self.get_advertisement()
        await self.check_owner(advertisement)

        if "title" in json_data:
            advertisement.title = json_data["title"]

        if "description" in json_data:
            advertisement.description = json_data["description"]

        await add_advertisement(advertisement, self.session)

        advertisement = await self.get_advertisement()
        return web.json_response(advertisement.dict)

    async def delete(self):
        advertisement = await self.get_advertisement()
        await self.check_owner(advertisement)

        await self.session.delete(advertisement)
        await self.session.commit()

        return web.Response(status=204)


app.add_routes(
    [
        web.view("/users", UserView),
        web.view("/login", LoginView),
        web.view("/advertisements", AdvertisementListView),
        web.view(r"/advertisements/{advertisement_id:d+}", AdvertisementView),
    ]
)


if __name__ == "__main__":
    web.run_app(app, host="127.0.0.1", port=8081)
