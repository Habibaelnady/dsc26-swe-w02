
"""HTTP layer for the Tawseel parcel service."""

from uuid import uuid4
from secrets import token_urlsafe

from fastapi import FastAPI, Query, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.domain import (
    EventType,
    InvalidTransition,
    Parcel,
    ParcelState,
    apply_event,
)

class ParcelCreate(BaseModel):
    merchant_ref: str = Field(min_length=1, max_length=64, strict=True)
    cod_amount_piastres: int = Field(
        ge=0, le=5_000_000, strict=True
    )
    address_text: str = Field(min_length=1, max_length=500, strict=True)


class EventRequest(BaseModel):
    type: EventType

class ProblemException(Exception):
    def __init__(self, status: int, title: str):
        self.status = status
        self.title = title


def problem_response(status: int, title: str, errors=None):
    body = {
        "type": "about:blank",
        "title": title,
        "status": status,
    }

    if errors is not None:
        body["errors"] = errors

    return JSONResponse(
        status_code=status,
        content=body,
        media_type="application/problem+json",
    )


def parcel_to_dict(parcel: Parcel):
    return {
        "id": parcel.id,
        "merchant_ref": parcel.merchant_ref,
        "cod_amount_piastres": parcel.cod_amount_piastres,
        "address_text": parcel.address_text,
        "state": parcel.state.value,
        "attempts": parcel.attempts,
    }

def create_app() -> FastAPI:
    app = FastAPI()

    parcels = {}
    creation_order = []
    sequence_numbers = {}
    cursor_positions = {}

    @app.exception_handler(ProblemException)
    async def handle_problem(request: Request, exc: ProblemException):
        return problem_response(exc.status, exc.title)

    @app.exception_handler(RequestValidationError)
    async def handle_validation(request: Request, exc: RequestValidationError):
        errors = []
        seen = set()

        for error in exc.errors():
            location = tuple(error["loc"])

            if location not in seen:
                seen.add(location)
                errors.append({
                    "loc": list(error["loc"]),
                    "msg": error["msg"],
                })

        return problem_response(
            422,
            "Unprocessable Content",
            errors,
        )

    @app.exception_handler(StarletteHTTPException)
    async def handle_http_error(request: Request, exc: StarletteHTTPException):
        titles = {
            404: "Not Found",
            405: "Method Not Allowed",
        }

        return problem_response(
            exc.status_code,
            titles.get(exc.status_code, "HTTP Error"),
        )

    # 1. Create parcel

    @app.post(
        "/v1/parcels",
        status_code=201,
        operation_id="createParcel",
        responses={
            409: {"description": "Duplicate merchant reference"},
            422: {"description": "Invalid request body"},
        },
    )
    def create_parcel(data: ParcelCreate, response: Response):
        for existing in parcels.values():
            if existing.merchant_ref == data.merchant_ref:
                raise ProblemException(409, "Conflict")

        parcel_id = f"pcl_{uuid4().hex}"

        parcel = Parcel(
            id=parcel_id,
            merchant_ref=data.merchant_ref,
            cod_amount_piastres=data.cod_amount_piastres,
            address_text=data.address_text,
        )

        parcels[parcel_id] = parcel
        creation_order.append(parcel_id)
        sequence_numbers[parcel_id] = len(creation_order)

        response.headers["Location"] = f"/v1/parcels/{parcel_id}"

        return parcel_to_dict(parcel)

    # 2. Get one parcl

    @app.get(
        "/v1/parcels/{parcel_id}",
        operation_id="getParcel",
        responses={
            404: {"description": "Parcel not found"},
        },
    )
    def get_parcel(parcel_id: str):
        parcel = parcels.get(parcel_id)

        if parcel is None:
            raise ProblemException(404, "Not Found")

        return parcel_to_dict(parcel)

    # 3. List parcels with pagination

    @app.get(
        "/v1/parcels",
        operation_id="listParcels",
        responses={
            400: {"description": "Invalid cursor"},
            422: {"description": "Invalid state or limit"},
        },
    )
    def list_parcels(
        state: ParcelState | None = None,
        limit: int = Query(default=20, ge=1, le=100),
        cursor: str | None = None,
    ):
        if cursor is not None:
            if cursor not in cursor_positions:
                raise ProblemException(400, "Bad Request")

            start_after = cursor_positions[cursor]
        else:
            start_after = 0

        matching = []

        for parcel_id in creation_order:
            if sequence_numbers[parcel_id] <= start_after:
                continue

            parcel = parcels[parcel_id]

            if state is None or parcel.state == state:
                matching.append(parcel)

            if len(matching) > limit:
                break

        page = matching[:limit]

        if len(matching) > limit:
            next_cursor = token_urlsafe(24)
            cursor_positions[next_cursor] = sequence_numbers[page[-1].id]
        else:
            next_cursor = None

        return {
            "items": [parcel_to_dict(parcel) for parcel in page],
            "next_cursor": next_cursor,
        }

    # 4. Record parcel event

    @app.post(
        "/v1/parcels/{parcel_id}/events",
        operation_id="recordParcelEvent",
        responses={
            404: {"description": "Parcel not found"},
            409: {"description": "Invalid state transition"},
            422: {"description": "Unknown or missing event type"},
        },
    )
    def record_parcel_event(parcel_id: str, data: EventRequest):
        parcel = parcels.get(parcel_id)

        if parcel is None:
            raise ProblemException(404, "Not Found")

        try:
            updated_parcel = apply_event(parcel, data.type)

        except InvalidTransition:
            raise ProblemException(409, "Conflict")

        parcels[parcel_id] = updated_parcel

        return parcel_to_dict(updated_parcel)

    return app


# Application used by uvicorn
app = create_app()
