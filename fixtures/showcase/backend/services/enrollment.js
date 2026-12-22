const Enrollment = require("../models/Enrollment");

async function create(student) {
  return Enrollment.create(student);
}

async function list() {
  return Enrollment.find();
}

async function revise(student) {
  return Enrollment.updateOne(student);
}

module.exports = { create, list, revise };
