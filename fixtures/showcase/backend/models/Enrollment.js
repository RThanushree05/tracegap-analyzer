const enrollments = new Map();

function create(student) {
  enrollments.set(student.id, student);
  return student;
}

function find() {
  return Array.from(enrollments.values());
}

function updateOne(student) {
  enrollments.set(student.id, student);
  return student;
}

module.exports = { create, find, updateOne };
