import axios from "axios";

export function createEnrollment(student) {
  return axios.post("/api/enrollment/new", student);
}

export function readEnrollments() {
  return axios.get("/api/enrollments");
}

export function reviseEnrollment(student) {
  return axios.post("/api/enrollments/revise", student);
}
