/*
 * config.hpp
 *
 * Doc file tham so dang "ten = gia_tri  # ghi chu" (dac ta 0.2, muc 8: tham so khong viet cung trong code).
 *  - Dong trong va phan sau dau # bi bo qua.
 *  - Goi load() nhieu lan de doc nhieu file (vd. params.ini va camera.ini). Ten trung giua cac file la loi.
 *  - get(ten, so): gia tri phai la so, khong phai so thi ghi vao errors().
 *    get(ten, chuoi): lay nguyen van (vd. url camera).
 *    Ten khong co trong file thi giu gia tri mac dinh cua code.
 *  - unused(): cac ten co trong file nhung khong ai doc, nghia la go sai ten. Nen coi la loi.
 */
#ifndef CONFIG_HPP
#define CONFIG_HPP

#include <cstdlib>
#include <fstream>
#include <map>
#include <string>
#include <vector>

class Config
{
public:
    bool load(const std::string &path, std::string *err)
    {
        std::ifstream f(path);
        if (!f) {
            *err = "khong mo duoc file " + path;
            return false;
        }
        std::string line;
        int n = 0;
        while (std::getline(f, line)) {
            n++;
            // Notepad cua Windows them BOM UTF-8 vao dau file, bo di de ten dau tien khong bi dinh ky tu la
            if (n == 1 && line.compare(0, 3, "\xEF\xBB\xBF") == 0)
                line.erase(0, 3);
            const size_t hash = line.find('#');
            if (hash != std::string::npos)
                line.erase(hash);
            line = trim(line);
            if (line.empty())
                continue;
            const size_t eq = line.find('=');
            if (eq == std::string::npos) {
                *err = path + " dong " + std::to_string(n) + ": thieu dau '='";
                return false;
            }
            const std::string key = trim(line.substr(0, eq));
            const std::string val = trim(line.substr(eq + 1));
            if (key.empty() || val.empty()) {
                *err = path + " dong " + std::to_string(n) + ": can 'ten = gia tri', gap '" + line + "'";
                return false;
            }
            if (vals_.count(key)) {
                *err = path + " dong " + std::to_string(n) + ": ten '" + key + "' bi trung (" + vals_[key].where + ")";
                return false;
            }
            vals_[key] = {val, path + " dong " + std::to_string(n)};
        }
        return true;
    }

    // Co trong file thi ghi vao out va tra true
    template <typename T>
    bool get(const std::string &key, T &out)
    {
        auto it = vals_.find(key);
        if (it == vals_.end())
            return false;
        used_[key] = true;
        char *end = nullptr;
        const double v = std::strtod(it->second.text.c_str(), &end);
        if (*end != '\0') {
            errors_.push_back(it->second.where + ": '" + key + "' can la so, gap '" + it->second.text + "'");
            return false;
        }
        out = static_cast<T>(v);
        return true;
    }

    bool get(const std::string &key, std::string &out)
    {
        auto it = vals_.find(key);
        if (it == vals_.end())
            return false;
        used_[key] = true;
        out = it->second.text;
        return true;
    }

    std::vector<std::string> unused() const
    {
        std::vector<std::string> r;
        for (const auto &kv : vals_)
            if (!used_.count(kv.first))
                r.push_back(kv.first);
        return r;
    }

    const std::vector<std::string> &errors() const { return errors_; }

private:
    static std::string trim(const std::string &s)
    {
        const char *ws = " \t\r\n";
        const size_t a = s.find_first_not_of(ws);
        if (a == std::string::npos)
            return "";
        return s.substr(a, s.find_last_not_of(ws) - a + 1);
    }

    struct Value {
        std::string text;
        std::string where;  // "file dong n", de bao loi
    };
    std::map<std::string, Value> vals_;
    std::map<std::string, bool> used_;
    std::vector<std::string> errors_;
};

#endif
