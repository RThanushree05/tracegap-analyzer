const express = require("express");
const router = express.Router();
const { createEnrollment, readEnrollments, reviseEnrollment } = require("../controllers/enrollment");

router.post("/new", createEnrollment);
router.get("/", readEnrollments);
router.put("/revise", reviseEnrollment);
router.post("/confirm", (req, res) => {
  res.json({ success: true });
});

module.exports = router;
