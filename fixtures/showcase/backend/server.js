const express = require("express");
const enrollmentRouter = require("./routes/enrollments");
const app = express();

app.use(express.json());
app.use("/api/enrollments", enrollmentRouter);
app.listen(3000);
