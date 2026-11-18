import axios from "axios";

export async function loadGithubUsers() {
  return axios.get("https://api.github.com/users");
}
