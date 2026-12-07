FROM python:3.12-alpine

WORKDIR /srv

COPY server.py /srv/server.py

# The instance flag is handed over by the platform at run time. It is never
# baked into the image and never written to disk.
ENV FLAG=""

EXPOSE 8080

CMD ["python", "-u", "/srv/server.py"]
