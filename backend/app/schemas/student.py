from pydantic import BaseModel


class StudentOut(BaseModel):
    id: int
    full_name: str
    registration_number: str
    department_id: int
    admission_year: int
    current_semester: int
