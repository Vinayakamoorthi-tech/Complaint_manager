# Build from the frontend/ directory:
#   docker build -t smart-complaint-frontend ./frontend
#
# In Docker Compose (Member 3), mount or add an nginx reverse-proxy config
# forwarding /api/ requests to http://backend:5000/api/ so the UI calls same-origin /api.

FROM nginx:1.27-alpine

RUN rm -rf /usr/share/nginx/html/*

COPY index.html /usr/share/nginx/html/index.html
COPY css /usr/share/nginx/html/css
COPY js /usr/share/nginx/html/js
COPY images /usr/share/nginx/html/images
COPY pages /usr/share/nginx/html/pages

EXPOSE 80

CMD ["nginx", "-g", "daemon off;"]
