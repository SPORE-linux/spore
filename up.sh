#!/bin/sh
rm -rf /opt/spore && git clone --depth=1 https://github.com/SPORE-linux/spore /opt/spore && sh /opt/spore/deploy.sh spore-setup && reboot
