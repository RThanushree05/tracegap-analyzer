import axios from "axios";

export async function registerUser(data) {
  return axios.post("/api/auth/register", data);
}
