*This project has been created as part of the 42 curriculum by wil.*

## Description
A small infrastructure of three containers with Docker Compose.

### Virtual Machines vs Docker
A virtual machine emulates hardware; Docker shares the host kernel.

### Secrets vs Environment Variables
Secrets are mounted as files; environment variables are visible to the process.

### Docker Network vs Host Network
A Docker network isolates the containers; the host network does not.

### Docker Volumes vs Bind Mounts
A named volume is managed by Docker; a bind mount is a host folder.

## Instructions
Create `srcs/.env` and `secrets/`, then run `make`.

## Resources
Docker documentation. AI was used to review the README.
