# Managed by Insiyab 4
server {
    listen 80;
    listen [::]:80;
    server_name __HOST__;
    access_log off;
    location ^~ /.well-known/acme-challenge/ {
        root /var/lib/insiyab/acme;
        try_files $uri =404;
    }
    location / { return 301 https://__HOST__$request_uri; }
}

server {
    listen 443 ssl;
    listen [::]:443 ssl;
    server_name __HOST__;
    ssl_certificate __CERT__;
    ssl_certificate_key __KEY__;
    ssl_protocols TLSv1.2 TLSv1.3;
    if ($host != "__HOST__") { return 421; }
    client_max_body_size 40m;
    access_log off;

    location ^~ /static/ {
        alias /opt/insiyab/current/public/;
        autoindex off;
        add_header Cache-Control "public, max-age=600, must-revalidate";
        add_header X-Content-Type-Options nosniff always;
    }

    # Only an authenticated response from Django can trigger this location.
    location ^~ /_studio/ {
        internal;
        alias /var/lib/insiyab/media/studio/;
        types { image/png png; image/svg+xml svg; }
        autoindex off;
        disable_symlinks on;
        add_header Content-Security-Policy "sandbox; default-src 'none'; style-src 'unsafe-inline'; img-src data:" always;
        add_header X-Content-Type-Options nosniff always;
        # Django supplies Cache-Control: private, no-store, no-cache via X-Accel-Redirect.
    }
    location / {
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $remote_addr;
        proxy_set_header X-Forwarded-Proto https;
        proxy_set_header X-Forwarded-Host "";
        proxy_set_header Forwarded "";
        proxy_redirect off;
        proxy_read_timeout 130s;
        proxy_pass http://unix:/run/insiyab/app.sock;
    }
}
