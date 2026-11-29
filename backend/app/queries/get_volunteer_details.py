from app.errors import ForbiddenError, NotFoundError
from app.persistence.availability_repository import AvailabilityRepository
from app.persistence.category_repository import CategoryRepository
from app.persistence.user_repository import UserRepository
from app.queries.search_volunteers import public_volunteer


class GetVolunteerDetails:
    """A volunteer's public profile, as a client sees it before sending a request."""

    def __init__(
        self,
        users: UserRepository | None = None,
        categories: CategoryRepository | None = None,
        availability: AvailabilityRepository | None = None,
    ):
        self.users = users or UserRepository()
        self.categories = categories or CategoryRepository()
        self.availability = availability or AvailabilityRepository()

    def execute(self, user_id: int, volunteer_id: int) -> dict:
        user = self.users.get_by_id(user_id)
        if user is None:
            raise NotFoundError("User not found")
        if "CLIENT" not in user.roles():
            raise ForbiddenError("Client role is required")

        volunteer = self.users.get_by_id(volunteer_id)
        if volunteer is None or "VOLUNTEER" not in volunteer.roles():
            raise NotFoundError("Volunteer not found")

        return public_volunteer(
            volunteer,
            self.categories.list_for_volunteer(volunteer.id),
            self.availability.list_for_volunteer(volunteer.id),
        )
