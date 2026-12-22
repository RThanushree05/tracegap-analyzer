const enrollmentService = require("../services/enrollment");

async function createEnrollment(req, res) {
  const enrollment = await enrollmentService.create(req.body);
  res.status(201).json(enrollment);
}

async function readEnrollments(req, res) {
  const enrollments = await enrollmentService.list();
  res.json(enrollments);
}

async function reviseEnrollment(req, res) {
  const enrollment = await enrollmentService.revise(req.body);
  res.json(enrollment);
}

module.exports = { createEnrollment, readEnrollments, reviseEnrollment };
