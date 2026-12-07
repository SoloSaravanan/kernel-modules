%global module1 linuwu_sense
%global module2 xpad

# Feature: sign modules at install time, like nvidia-driver. Signs with the
# machine's own MOK key in /etc/keys/modsign.* when that key pair exists.
%define sign_module 1

%if %{sign_module}
%define sign_tool %(gzip -c %{SOURCE8} | base64)
%endif

%if 0%{?__isa_bits} == 64
%global elf_bits ()(64bit)
%endif
%global kernel_ver_real %(rpm -q kernel-devel --qf '%{VERSION}-%{RELEASE}.%{ARCH}' | head -n1)
%global kver_upstream %(rpm -q kernel-devel --qf '%{VERSION}' | head -n1)
%global kver_release %(rpm -q kernel-devel --qf '%{RELEASE}' | head -n1)

Name:             kernel-modules-collection
Version:          %{kver_upstream}
Release:          %{kver_release}
Summary:          Custom kernel modules for kernel %{kernel_ver_real}
License:          GPLv2
URL:              https://github.com/SoloSaravanan

%if %{sign_module}
Source8:          https://github.com/fxzxmic/sign-module/releases/download/v1.0.2/sign-module
%endif

BuildRequires:    make gcc kernel-devel
Requires(post):   kmod
Requires(postun): kmod

%if %{sign_module}
BuildRequires:    gzip
Requires(post):   %{_bindir}/base64
Requires(post):   %{_bindir}/gunzip
Requires(post):   libcrypto.so.3%{?elf_bits}
Requires(post):   liblzma.so.5%{?elf_bits}
Requires(post):   libc.so.6%{?elf_bits}
Requires(post):   libz.so.1%{?elf_bits}
%endif

Provides:         kmod(%{module1}) = %{version}-%{release}
Provides:         kmod(%{module2}) = %{version}-%{release}
Provides:         kernel-modules-for-kernel = %{kernel_ver_real}

Obsoletes:        kernel-modules-collection < %{version}-%{release}
Conflicts:        kernel-modules-collection < %{version}-%{release}

%description
This package provides collection of kernel modules built for kernel %{kernel_ver_real}.

%prep
cp -a %{_sourcedir}/Linuwu-Sense .
cp -a %{_sourcedir}/xpad .

%build
# Set up kernel build directory symlink
KVER_SHORT=$(echo %{kernel_ver_real} | sed 's/\.x86_64$//' | sed 's/\.aarch64$//')
echo "Kernel version: %{kernel_ver_real}"
echo "Kernel short version: $KVER_SHORT"
echo "Available kernel sources:"
ls -la /usr/src/kernels/ || echo "No /usr/src/kernels directory"

# Find the actual kernel source directory
KERNEL_SRC=$(ls -1d /usr/src/kernels/* 2>/dev/null | head -n1)
if [ -z "$KERNEL_SRC" ]; then
    echo "ERROR: No kernel sources found in /usr/src/kernels/"
    exit 1
fi
echo "Using kernel source: $KERNEL_SRC"

# Create symlink
if [ ! -e /lib/modules/%{kernel_ver_real}/build ]; then
    mkdir -p /lib/modules/%{kernel_ver_real}
    ln -sf "$KERNEL_SRC" /lib/modules/%{kernel_ver_real}/build
fi
echo "Symlink created:"
ls -la /lib/modules/%{kernel_ver_real}/build

make KVER=%{kernel_ver_real} -C Linuwu-Sense
make KVER=%{kernel_ver_real} -C xpad

%install
# linuwu_sense
mkdir -p %{buildroot}/lib/modules/%{kernel_ver_real}/kernel/drivers/platform/x86
install -m 644 Linuwu-Sense/%{module1}.ko \
    %{buildroot}/lib/modules/%{kernel_ver_real}/kernel/drivers/platform/x86/

# xpad
mkdir -p %{buildroot}/lib/modules/%{kernel_ver_real}/extra
install -m 644 xpad/%{module2}.ko \
    %{buildroot}/lib/modules/%{kernel_ver_real}/extra/

# Load the Acer driver fork at boot and avoid binding the in-kernel acer_wmi
# driver to the same WMI interfaces.
install -d -m 0755 %{buildroot}%{_sysconfdir}/modprobe.d
printf 'blacklist acer_wmi\n' > %{buildroot}%{_sysconfdir}/modprobe.d/linuwu_sense.conf
install -d -m 0755 %{buildroot}%{_sysconfdir}/modules-load.d
printf 'linuwu_sense\n' > %{buildroot}%{_sysconfdir}/modules-load.d/linuwu_sense.conf

%post
%if %{sign_module}
if [ -f %{_sysconfdir}/keys/modsign.key ] && [ -f %{_sysconfdir}/keys/modsign.der ]; then
    chown root:root %{_sysconfdir}/keys/modsign.*
    chmod 400 %{_sysconfdir}/keys/modsign.key
    chmod 444 %{_sysconfdir}/keys/modsign.der
    base64 -d << EOF | gunzip > %{_tmppath}/sign-module
%{sign_tool}
EOF
    chmod +x %{_tmppath}/sign-module
    for module in \
        /lib/modules/%{kernel_ver_real}/kernel/drivers/platform/x86/%{module1}.ko \
        /lib/modules/%{kernel_ver_real}/extra/%{module2}.ko; do
        if [ -f "$module" ] && [ -z "$(modinfo -F signer "$module" 2>/dev/null)" ]; then
            %{_tmppath}/sign-module sha256 %{_sysconfdir}/keys/modsign.key %{_sysconfdir}/keys/modsign.der "$module"
        fi
    done
    rm -f %{_tmppath}/sign-module
fi
%endif
/sbin/depmod -a %{kernel_ver_real} || true

%postun
/sbin/depmod -a %{kernel_ver_real} || true

%files
/lib/modules/%{kernel_ver_real}/kernel/drivers/platform/x86/%{module1}.ko
/lib/modules/%{kernel_ver_real}/extra/%{module2}.ko
%config(noreplace) %{_sysconfdir}/modprobe.d/linuwu_sense.conf
%config(noreplace) %{_sysconfdir}/modules-load.d/linuwu_sense.conf
