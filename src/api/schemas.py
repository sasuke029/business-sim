"""Request and response bodies. The business itself is checked by
src.world.business.Business.from_dict, the same check the command line uses,
so the API and the CLI can never disagree about what a valid business is."""
import uuid
from datetime import date, datetime
from typing import Any, Generic, Literal, TypeVar

from pydantic import BaseModel, ConfigDict, Field

Status = Literal["queued", "running", "finished", "failed"]


class BusinessIn(BaseModel):
    """The business, in the same shape as config/businesses/*.yaml."""
    model_config = ConfigDict(extra="allow", json_schema_extra={"example": {
        "name": "Slice of Heaven", "category": "takeaway", "cuisine": "pizza", "location": "greater_sydney",
        "average_spend_per_person": 18, "opening_hours": "16:00-22:00",
        "features": ["halal", "family_deals", "vegetarian_options"],
        "channels": ["walk_in", "phone", "delivery_apps"], "quality": "good",
        "description": "Wood-fired pizza made to order, halal meats, family deals, open late.",
        "menu": {"large pizza": 22, "garlic bread": 7},
        "marketing": {"launch_weeks": 4, "flyers": 5000, "social_media_weekly": 150, "opening_discount_pct": 15},
        "fixed_costs_weekly": {"rent": 1500, "wages": 5500, "other": 700}}})


class OwnerOut(BaseModel):
    id: uuid.UUID
    name: str
    email: str


class BusinessOut(BaseModel):
    id: uuid.UUID
    name: str
    spec: dict[str, Any]
    summary: dict[str, Any]
    created_at: datetime
    owner: OwnerOut | None = None          # shown to admins


class SimulationIn(BaseModel):
    """Every field is optional: {} runs 10 times over 12 weeks from next Monday."""
    model_config = ConfigDict(json_schema_extra={"example": {"runs": 10, "price_response": True,
                                                             "use_first_impressions": True}})
    runs: int = Field(10, ge=1, description="Repeated runs with different seeds (results are a median and range)")
    weeks: int | None = Field(None, ge=1, description="Default: 12")
    start_date: date | None = Field(None, description="First day; default: next Monday")
    price_response: bool = Field(True, description="Also simulate prices 20% lower to 20% higher (slower)")
    use_first_impressions: bool = Field(True, description="Use the latest finished first impressions, if any")


class JobOut(BaseModel):
    id: uuid.UUID
    business_id: uuid.UUID
    status: Status
    progress: float
    message: str
    error: str | None
    params: dict[str, Any]
    created_at: datetime
    started_at: datetime | None
    finished_at: datetime | None


class SimulationOut(JobOut):
    impression_run_id: uuid.UUID | None
    links: dict[str, str]


class ImpressionsIn(BaseModel):
    model_config = ConfigDict(json_schema_extra={"example": {"sample": 20, "quotes": True}})
    sample: int = Field(20, ge=2, le=400, description="Agents to ask; each answers two questions")
    quotes: bool = Field(True, description="Also write 'why I did not buy' quotes")
    seed: int = 0


class ImpressionsOut(JobOut):
    model: str | None
    summary: dict[str, Any] | None
    quotes: dict[str, Any] | None


class DecisionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    version: str
    day: int
    agent_id: int
    outcome: str
    reason: str
    channel: str
    chosen: int


T = TypeVar("T")


class Page(BaseModel, Generic[T]):
    total: int
    limit: int
    offset: int
    items: list[T]


class Person(BaseModel):
    agent_id: int
    first_name: str
    age: str
    sex: str
    status: Literal["bought", "went_elsewhere", "never_heard", "no_need"]
    visits: int
    weight: float = 1.0          # how many people this resident stands for, relative to the average


class SuburbOut(BaseModel):
    code: str
    name: str
    adults: int                  # aged 15+, 2021 Census
    people: int                  # all ages
    area_sqkm: float | None = None
    region: str                  # greater_sydney or rest_of_nsw (the business's location values)


class PeopleOut(BaseModel):
    version: str
    counts: dict[str, int]
    real_people: dict[str, int] = {}     # the same groups in real people (weights x people per resident)
    people: list[Person]


class AgentOut(BaseModel):
    agent_id: int
    attributes: dict[str, Any]
    persona: dict[str, Any] | None


class Problem(BaseModel):
    detail: str
    problems: list[str] = []
