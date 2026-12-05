# ios3ds-cydia tools Makefile

PREFIX ?= /usr
DESTDIR ?=
BINDIR = $(PREFIX)/bin
LIBEXECDIR = $(PREFIX)/libexec
SHAREDIR = $(PREFIX)/share/ios3ds
ETCDIR = $(PREFIX)/etc

PYTHON = python3

SCRIPTS = \
	cydia_update_daemon.py \
	cydia_repo_manager.py \
	substrate_compat.py \
	conflict_detector.py \
	tlsfix_integration.py

INSTALL_SCRIPTS = $(addprefix $(DESTDIR)$(LIBEXECDIR)/, $(SCRIPTS:.py=))

# Wrapper scripts for /usr/bin
WRAPPERS = \
	ios3ds-cydia-updates \
	ios3ds-cydia-repo \
	ios3ds-substrate-compat \
	ios3ds-tweak-conflicts \
	ios3ds-tlsfix-integration

INSTALL_WRAPPERS = $(addprefix $(DESTDIR)$(BINDIR)/, $(WRAPPERS))

# Launch daemon plists
PLISTS = \
	com.ios3ds.cydia-updates.plist

INSTALL_PLISTS = $(addprefix $(DESTDIR)$(ETCDIR)/launchd/, $(PLISTS))

all: $(SCRIPTS)

install: $(INSTALL_SCRIPTS) $(INSTALL_WRAPPERS) $(INSTALL_PLISTS)

$(DESTDIR)$(LIBEXECDIR)/%: %.py
	@mkdir -p $(DESTDIR)$(LIBEXECDIR)
	install -m 755 $< $@

$(DESTDIR)$(BINDIR)/ios3ds-cydia-updates:
	@mkdir -p $(DESTDIR)$(BINDIR)
	echo '#!/bin/sh' > $@
	echo 'exec /usr/libexec/cydia_update_daemon "$$@"' >> $@
	chmod 755 $@

$(DESTDIR)$(BINDIR)/ios3ds-cydia-repo:
	@mkdir -p $(DESTDIR)$(BINDIR)
	echo '#!/bin/sh' > $@
	echo 'exec /usr/libexec/cydia_repo_manager "$$@"' >> $@
	chmod 755 $@

$(DESTDIR)$(BINDIR)/ios3ds-substrate-compat:
	@mkdir -p $(DESTDIR)$(BINDIR)
	echo '#!/bin/sh' > $@
	echo 'exec /usr/libexec/substrate_compat "$$@"' >> $@
	chmod 755 $@

$(DESTDIR)$(BINDIR)/ios3ds-tweak-conflicts:
	@mkdir -p $(DESTDIR)$(BINDIR)
	echo '#!/bin/sh' > $@
	echo 'exec /usr/libexec/conflict_detector "$$@"' >> $@
	chmod 755 $@

$(DESTDIR)$(BINDIR)/ios3ds-tlsfix-integration:
	@mkdir -p $(DESTDIR)$(BINDIR)
	echo '#!/bin/sh' > $@
	echo 'exec /usr/libexec/tlsfix_integration "$$@"' >> $@
	chmod 755 $@

$(DESTDIR)$(ETCDIR)/launchd/com.ios3ds.cydia-updates.plist: com.ios3ds.cydia-updates.plist
	@mkdir -p $(DESTDIR)$(ETCDIR)/launchd
	install -m 644 $< $@

# Generate the launch daemon plist
com.ios3ds.cydia-updates.plist:
	@echo '<?xml version="1.0" encoding="UTF-8"?>' > $@
	@echo '<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">' >> $@
	@echo '<plist version="1.0">' >> $@
	@echo '<dict>' >> $@
	@echo '	<key>Label</key>' >> $@
	@echo '	<string>com.ios3ds.cydia-updates</string>' >> $@
	@echo '	<key>ProgramArguments</key>' >> $@
	@echo '	<array>' >> $@
	@echo '		<string>/usr/bin/python3</string>' >> $@
	@echo '		<string>/usr/libexec/cydia_update_daemon</string>' >> $@
	@echo '		<string>--interval</string>' >> $@
	@echo '		<string>3600</string>' >> $@
	@echo '	</array>' >> $@
	@echo '	<key>RunAtLoad</key>' >> $@
	@echo '	<true/>' >> $@
	@echo '	<key>KeepAlive</key>' >> $@
	@echo '	<dict>' >> $@
	@echo '		<key>SuccessfulExit</key>' >> $@
	@echo '		<false/>' >> $@
	@echo '		<key>Crashed</key>' >> $@
	@echo '		<true/>' >> $@
	@echo '	</dict>' >> $@
	@echo '	<key>StandardOutPath</key>' >> $@
	@echo '	<string>/var/log/cydia-updates.log</string>' >> $@
	@echo '	<key>StandardErrorPath</key>' >> $@
	@echo '	<string>/var/log/cydia-updates.log</string>' >> $@
	@echo '	<key>UserName</key>' >> $@
	@echo '	<string>root</string>' >> $@
	@echo '	<key>StartInterval</key>' >> $@
	@echo '	<integer>3600</integer>' >> $@
	@echo '</dict>' >> $@
	@echo '</plist>' >> $@

clean:
	rm -f com.ios3ds.cydia-updates.plist
	rm -f $(WRAPPERS)

.PHONY: all install clean